---
type: "plan"
id: "2026-12-26-draft-g3rqsw-classify-runner-speed-on-what-job-time-depends-on"
title: "Classify Runner Speed on What Job Time Actually Depends On Implementation Plan"
date: "2026-12-26T18:34:08+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "draft"
work_item_id: "work-item:draft-g3rqsw"
parent: "work-item:draft-g3rqsw"
derived_from: ["codebase-research:2026-12-26-draft-g3rqsw-classifying-runner-speed-on-what-job-time-depends-on"]
relates_to: ["plan:2026-12-23-PP-1063-judge-experiment-arms-within-a-measured-runner-speed-class"]
tags: ["build-system", "ci", "measurement", "experiments", "speed-classes"]
revision: "ef0e7118826bb8e3efca8c87e8e4101199cc59d1"
repository: "accelerator"
last_updated: "2026-12-26T18:34:08+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Classify Runner Speed on What Job Time Actually Depends On Implementation Plan

## Overview

The work item (`meta/work/drafts/draft-g3rqsw-classify-runner-speed-on-what-job-time-actually-depends-on.md`)
asks for a classifying measure, built from figures the record already
holds, that stops the false rejection E1 met inside PP-1063's fast class
while still catching a real regression. Its Requirement 1 makes the
choice the first phase: judge every candidate offline against the
**(selection)** criteria, and record the results here before any commit
that adopts a measure.

That evaluation has been run (Phase 1, results below). **No candidate
qualifies.** So this plan carries out the item's negative path
(Requirement 5). It records the search in the ledger, adds a one-line
README pointer, hands the search and PP-1022's Blocks edge to a
follow-up item under PP-1014, and closes the item as done. The calibration
file and every other file under `tasks/` stay unchanged.

The adopting path (Path B) is kept as conditional phases. They run only if
a re-run of Phase 1's evaluation, for example with a candidate a reviewer
adds, finds a qualifying measure. Path A and Path B are mutually
exclusive. Phase 1's gate chooses between them.

## Current State Analysis

From the research document
(`meta/research/codebase/2026-12-26-draft-g3rqsw-classifying-runner-speed-on-what-job-time-depends-on.md`):

- Calibration groups warm repetitions by release-guard time, with a gap
  of more than 10% starting a new group (`speed_groups`,
  `tasks/shared/ci_timing/speed_calibration.py:286`). Each part's guard
  band is the widest highest-less-lowest spread (`guard_band`, `:299`).
  A part separates when every adjacent gap exceeds twice its band
  (`:332`). Class span is the group's observed span widened by the band
  (`_classes`, `:395`).
- The file (`calibration_file.py`) is `format_version = 1`, with one
  `classifying_part` and one `guard_band_seconds` per stratum. Any other
  version is refused outright (`load_calibration_file`, `:218`).
- Placement reads one figure (`_placed_by_figure`,
  `speed_classes.py:173`). `recalibration_needed` comes only from
  left-out reasons (`comparison.py:659`).
- The record keeps, per part, the figure (`median_low` of 5 repeats),
  the lowest repeat and the highest repeat (`record.py:238`).
- Saved copies of `e1-release-guard-ubuntu-2` and
  `e1-release-guard-ubuntu-without-lane` are under
  `workspaces/e1-ubuntu-2/.accelerator-measure/ci/`. No copy of
  `speed-calibration-ubuntu-2` is saved anywhere. Its ledger entry does
  tabulate every repetition's figure, lowest and highest on all three
  parts, with release-guard time and warmth, which are exactly
  calibration's inputs.
- The calibration file in force has sha256
  `f2f1c4dbc6fc9a0201ec8f2712ea55085f2a7618e56e4d7e44e92e2c6d046ad2`.

## Desired End State

Path A (the path the recorded evaluation selects):

- `tasks/shared/ci_timing/runner_speed_calibration.toml`'s sha256 is
  still `f2f1c4db…46ad2`. Under `tasks/`, only `tasks/README.md`
  changes, and only by a pointer to the ledger entry.
- `meta/measurements/PP-1014-experiment-ledger.md` holds a "Classifying
  measure search" template and an entry under "Runner speed
  calibrations". The entry lists each candidate with its measured values
  and the selection criterion it failed, the calibration in force, the
  reproducing command and the follow-up.
- A follow-up work item under PP-1014 owns the search, may change the
  probe or the record, and cites the entry. PP-1022's `blocked_by` names
  the follow-up and not this item. This item's `blocks` no longer names
  PP-1022, and the follow-up's `blocks` does.
- This item's status is done, and `mise run` exits 0.

Verify with:

```bash
shasum -a 256 tasks/shared/ci_timing/runner_speed_calibration.toml
jj diff --from <commit before Phase 2A> --to @ --name-only | grep '^tasks/'
mise run
```

### Key Discoveries:

- The classes are calibration groups, and the groups come from
  release-guard time, not the probe
  (`speed_calibration.py:286`, `:395`). A classifying measure decides
  where boundaries fall between groups and how far a class reaches past
  its group. It cannot make a class narrower than its group.
- Under the all-core candidates, the fast class spans 0.5547–1.0121 s.
  E1's fast runs have all-core figures from 0.5737 to 0.9424 s
  (baseline) and 0.5782 to 0.7975 s (candidate), all inside it, so they
  are placed exactly as single-core places them. The arms' 7% all-core
  gap (medians 0.7328 → 0.7847 s) lies inside one group whose own
  all-core figures span 0.581–0.9858 s.
- The `RunnerSpeedClassification` protocol (`speed_classes.py`) lets
  any classification be passed to `compare_arms`. That is how the
  candidates were judged with the repository's own comparison.

## What We're NOT Doing

- Changing the probe, its contract line, the record, the grouping rule
  (release-guard, 10%), the 5% / 2 s rule, the 5-runs-per-class threshold
  or the overall verdict.
- Judging `e1-release-guard-ubuntu-without-lane` under any new
  calibration on Path A. No new calibration exists, so the item's
  hold-out is kept trivially.
- Fetching anything from GitHub. Everything is judged from the saved
  copies and the ledger table.
- The macOS statement and README documentation of a new measure, which
  Requirement 3 and 6 ask for only when a measure ships (Path B).
- Normalising timings by a probe figure (out of scope in the item).

## Implementation Approach

Phase 1 is the gate. It re-runs the committed evaluation command and
checks that the results match the table recorded below. The first check
is the control: today's classification (K0) must reproduce the ledger's
recorded E1 verdicts before any candidate's figures are trusted. If no
candidate meets every selection criterion, Path A (Phases 2A–4A) runs.
If one does, this plan is first updated with that candidate's row and
committed, and then Path B (Phases 2B–6B) runs.

Path A ships no production code. There is nothing to test-drive, so each
of its phases starts from a check that fails before the change and
passes after it (red, then green). Path B is strict TDD: every behaviour
starts as a failing test.

## Decision Log

- **D1. Candidates evaluated.** Each is computable from figure, lowest
  and highest, as Requirement 1 demands. K0 single-core with the widest
  spread is the control, the classification in force. The rest:
  - K1: all-core with the largest figure-less-lowest band.
  - K2: all-core with the median spread band.
  - K3: all-core with a trimmed widest spread band. Trimming drops the
    single widest spread. The record holds no per-repeat data, so this
    is the only trimming available.
  - K4: all-core with the median spread band floored at the largest
    figure-less-lowest, so Requirement 2's floor holds by construction.
  - K5 and K6: all-core and single-core together, with the K1 and K4
    bands respectively, placed only when both agree.
  - K7: all-core and single-core together, each with the widest spread
    band.
  Memory is not a candidate: in `speed-calibration-ubuntu-2` its groups
  overlap by 0.0888 s, whatever band it gets.
- **D2. Calibration inputs come from the ledger table, not run copies.**
  No copy of `speed-calibration-ubuntu-2` is saved. Its ledger entry
  holds every input calibration reads, to the same four decimals the
  record holds. The control reproduces the committed calibration exactly
  (single-core band 0.0045 s, classes 0.0474–0.083 and 0.0881–0.1087 s).
- **D3. The A/A selection criterion is recorded as not evaluated.**
  Judging `speed-calibration-ubuntu-2`'s arms needs their task times,
  which only the unsaved copies hold. It cannot change the outcome,
  because every candidate that calibrates already fails the E1 criterion.
  Re-fetching would break the zero-request rule for no decision value.
  The follow-up item carries the re-fetch deadline (about 2027-03-24).
- **D4. "Placing figures disagree" is counted apart.** In the evaluation,
  a multi-figure candidate counts a job whose figures fall in different
  classes' spans as disagreeing, separately from unclassified. No E1 job
  disagreed under K5 or K6. Their coverage loss is jobs lying outside
  every class span on at least one of the two figures, which leaves the
  slow class too thin.
- **D5. The negative path's README change is one pointer sentence**, in
  the "Runner speed calibration" section's "When to recalibrate"
  paragraph. The item allows only a pointer.
- **D6. A new ledger template, "Classifying measure search".** The
  ledger allows no text outside a kind's fields. The search is not a
  calibration (it writes no entry), so it gets its own template in
  "Templates". The entry itself sits under "Runner speed calibrations",
  as Requirement 5 places it.
- **D7. The follow-up item is created as a draft and promoted before
  the edges move.** Then PP-1022's `blocked_by` and the follow-up's
  `blocks` name a tracker ID, which sync can push as a Linear relation.
- **D8. Path B's old-version entries (conditional).** Requirement 2 says
  an entry of the old version is read as uncalibrated, with
  recalibration asked for. Path B reads every stratum of a
  `format_version = 1` file as a **stale entry**. Its jobs take PP-1063's
  uncalibrated outcome (judged as one class, `every runner
  (uncalibrated)`, `stratum_uncalibrated` true), and `recalibration_needed`
  is true. The AC's "left out as uncalibrated" is read as that outcome,
  which is the only uncalibrated outcome PP-1063 defines. Writing an
  entry into a stale file regenerates the file at the new version, and
  the written line names the stale strata it dropped.
- **D9. Path B's file shape (conditional).** It uses
  `format_version = 2`. Each stratum names `classifying_measure` and
  `why_this_measure`, and holds one `[[stratum.placing_figure]]` table
  per placing figure: `part`, `guard_band_rule` and
  `guard_band_seconds`, with `[[stratum.placing_figure.class]]` spans.
  Class names and order must match across placing figures, and each
  figure's spans are ordered and apart.

## Phase 1: Evaluate the Candidates Offline (the Gate)

### Overview

Reproduce the evaluation from the saved records with no request, check
the control first, and confirm the recorded table. This decides the path.

### Steps

1. **Control first (red until it matches).** Run the evaluation script
   from the research document's appendix:

   ```bash
   mise exec -- uv run python -I -c "import sys; sys.path.insert(0, '.'); \
     sys.argv = ['x', \
       '<ledger with the speed-calibration-ubuntu-2 entry>', \
       '<root holding e1-release-guard-ubuntu-2 copies>']; \
     exec(open('<script extracted from the research appendix>').read())"
   ```

   The ledger with that entry is this repository's
   `meta/measurements/PP-1014-experiment-ledger.md` once PP-1043 has
   merged. Until then it is PP-1043's branch copy. The copies root is the
   `e1-ubuntu-2` workspace's `.accelerator-measure/ci/` or any root the
   CI timing tool has re-fetched them into. Before any other row is read,
   K0 must show: band 0.0045 s; classes 0.0474–0.0830 and 0.0881–0.1087 s;
   fast 15/15 rejected naming `build:cli:fixture-size` and
   `build:server:dev`; slow 11/8 within noise; 26/27 and 23/23 judged.
   These match the ledger entry for `e1-release-guard-ubuntu-2` and
   `measure:compare-ci --offline --copies <root>`'s report.
2. **Read every candidate's row** and check it against the table below.
3. **Decide.** No candidate meets every selection criterion, so Path A
   follows. If a re-run with an added candidate finds one that does,
   first add its row here and commit this plan, then follow Path B.

### Recorded evaluation

Calibration (`speed-calibration-ubuntu-2`, 20 warm repetitions): groups
of 15 fast and 5 slow. All-core adjacent gap 0.0545 s, single-core
0.0141 s. Largest figure-less-lowest: all-core 0.0263 s (candidate rep
4), single-core 0.0013 s.

E1 (`e1-release-guard-ubuntu-2`): 27 baseline and 23 candidate landed
repetitions; figure under test `job:e1-release-guard-ubuntu-2 /
ubuntu-latest`. The release-guard task figure gives the same class
verdicts.

Selection criteria (the item's ACs marked **(selection)**):

- **S1**: holds, every gap more than twice its band, and every band at
  least the largest figure-less-lowest.
- **S2**: at least 80% of each arm judged, with no pre-lane task named,
  where the old calibration names one.
- **S3**: the A/A arms judged, with at least one class judged and not
  rejected.
- **S4**: +10% on `build:server:dev` rejected in every judged class,
  naming it.

| candidate | bands (s) | S1 holds; band ≥ floor; narrowest gap ÷ 2·band | S2 judged runs (b, c); pre-lane named | S3 | S4 | smallest rise named everywhere | tie-break: judged E1 runs; narrowest multiple | fails |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| K0 single-core, widest spread (control, in force) | 0.0045 | yes; yes; 1.567 | 26/27 (96%), 23/23 (100%); yes: `build:cli:fixture-size`, `build:server:dev` (fast) | not evaluated (D3) | yes | 10% | 49; 1.567 | S2 |
| K1 all-core, largest figure-less-lowest | 0.0263 | yes; yes; 1.036 | 26/27, 23/23; yes (same two, fast) | not evaluated | yes | 9% | 49; 1.036 | S2 |
| K2 all-core, median spread | 0.0247 | yes; **no** (0.0247 < 0.0263); 1.103 | 26/27, 23/23; yes (fast) | not evaluated | yes | 9% | 49; 1.103 | S1, S2 |
| K3 all-core, trimmed widest spread | 0.2996 | **no** (0.0545 ≤ 0.5992); yes; 0.091 | not judged | not evaluated | not judged | — | — | S1 |
| K4 all-core, median spread floored | 0.0263 | yes; yes; 1.036 | 26/27, 23/23; yes (fast) | not evaluated | yes | 9% | 49; 1.036 | S2 |
| K5 all-core + single-core, largest figure-less-lowest | 0.0263; 0.0013 | yes; yes; 1.036 and 5.423 | 15/27 (56%), 15/23 (65%), slow too thin (9 b, 4 c); 0 disagree; yes (fast) | not evaluated | yes | 1% | 30; 1.036 | S2 (coverage and pre-lane) |
| K6 all-core + single-core, median floored | 0.0263; 0.0013 | yes; yes; 1.036 and 5.423 | as K5 | not evaluated | yes | 1% | 30; 1.036 | S2 (coverage and pre-lane) |
| K7 all-core + single-core, widest spread | 0.3116; 0.0045 | **no** (all-core 0.087); yes; 0.087 and 1.567 | not judged | not evaluated | not judged | — | — | S1 |

Class spans of the candidates that hold, for the ledger:

- K1, K4 and the all-core figure of K5 and K6: fast 0.5547–1.0121 s,
  slow 1.0140–1.4265 s.
- K2: fast 0.5563–1.0105 s, slow 1.0156–1.4249 s.
- The single-core figure of K5 and K6: fast 0.0506–0.0798 s, slow
  0.0913–0.1055 s.

Outcome: **no candidate qualifies**, so Path A follows. The criterion
that rules out every calibrating candidate is S2: the fast class still
names `build:server:dev` and `build:cli:fixture-size`.

### Success Criteria:

#### Automated Verification:

- [ ] The control row reproduces the ledger's E1 verdicts and the
      committed calibration's spans exactly.
- [ ] Every candidate row matches the table above.
- [ ] The script's run makes no request: the copy source is read-only,
      and the run is `offline=True`.

#### Manual Verification:

- [ ] This plan, with the table, is committed before any commit that
      judges `e1-release-guard-ubuntu-without-lane` under a new
      calibration.

---

## Path A: No Candidate Qualifies

### Phase 2A: Record the Search in the Ledger

#### Overview

Add a "Classifying measure search" template and the entry for this
search under "Runner speed calibrations".

#### Changes Required:

**Check first (red)**: `grep -n "Classifying measure search" meta/measurements/PP-1014-experiment-ledger.md`
finds nothing.

**File**: `meta/measurements/PP-1014-experiment-ledger.md`

1. In the intro, add "each classifying measure search" to the list of
   what the ledger records.
2. Under "Templates", after "Runner speed calibration", add:

   ````markdown
   ### Classifying measure search

   ```markdown
   #### <work item> classifying measure search: <qualified or no candidate qualifies>

   - **Work item**: <the work item that ran the search>
   - **Calibration in force**: <the calibration file's sha256, its
     stratum, classifying part and guard band>
   - **Source experiments and runs**: <the calibration experiment and
     its run IDs, and each judged experiment with its run IDs per arm>
   - **Selection criteria**: <each criterion the work item names>
   - **Candidates**: <a table with a row per candidate: its placing
     figures and guard band rule, its guard bands, its measured value on
     each selection criterion, and the first criterion it failed, or
     none>
   - **Outcome**: <the chosen measure and why, or that none qualified
     and the criterion that ruled out every candidate>
   - **Reproduction**: <the command that reproduces the candidates'
     values from the saved records, and where its script is kept>
   - **Follow-up**: <the work item that takes the search over, or none>
   ```
   ````

3. Under "Runner speed calibrations", after
   `speed-calibration-ubuntu-2: holds`, add
   `#### <this item's ID> classifying measure search: no candidate qualifies`.
   It fills every field from Phase 1's table:
   - The calibration in force: `f2f1c4db…46ad2`, ubuntu, single-core,
     0.0045 s.
   - The source runs:
     - `speed-calibration-ubuntu-2`: 51554964779 and 51554964640, read
       from its ledger table.
     - `e1-release-guard-ubuntu-2`: run IDs as in its entry.
   - The candidate table K0–K7.
   - The outcome, with S2 ruling out every calibrating candidate, and why
     (the fast group's all-core span contains E1's fast runs).
   - The reproduction: the research document's appendix.
   - The follow-up, filled in Phase 4A. Until then it reads `pending`.

   If PP-1043's ledger entries have not merged, this entry is rebased
   onto them when they do.

#### Success Criteria:

##### Automated Verification:

- [ ] The check above now finds the template and the entry.
- [ ] Every field of the template appears in the entry, with no text
      outside its fields:
      `grep -c "^- \*\*" ` over the entry gives 8.
- [ ] `mise run check` exits 0.

##### Manual Verification:

- [ ] Each candidate row's values agree with Phase 1's table.

---

### Phase 3A: Point the README at the Ledger Entry

#### Overview

Add one sentence to `tasks/README.md`'s "When to recalibrate" paragraph.

#### Changes Required:

**Check first (red)**: `grep -n "classifying measure search" tasks/README.md`
finds nothing.

**File**: `tasks/README.md` ("Runner speed calibration", "When to
recalibrate" paragraph). Append:

```markdown
Why ubuntu is still classified on single-core, and which other measures
the probe's recorded figures were judged on, is recorded in the ledger's
`<this item's ID> classifying measure search` entry.
```

#### Success Criteria:

##### Automated Verification:

- [ ] The check above finds the sentence.
- [ ] `jj diff --name-only` since Phase 1 lists no file under `tasks/`
      except `tasks/README.md`.
- [ ] `shasum -a 256 tasks/shared/ci_timing/runner_speed_calibration.toml`
      prints `f2f1c4dbc6fc9a0201ec8f2712ea55085f2a7618e56e4d7e44e92e2c6d046ad2`.
- [ ] `mise run check` exits 0.

---

### Phase 4A: Hand the Search to a Follow-Up and Close

#### Overview

Create the follow-up under PP-1014, move PP-1022's Blocks edge to it,
and close this item as done.

#### Changes Required:

**Check first (red)**: PP-1022's `blocked_by` names this item, and no
work item under PP-1014 cites the ledger entry
(`grep -rl "classifying measure search" meta/work` finds only this item,
if any).

1. **Create the follow-up** with `/accelerator:create-work-item`: a
   story under PP-1014, "Tooling and preconditions" group. It owns
   finding a classification under which E1's pre-lane tasks are not
   named, and it is free to change the probe, its contract line, the
   record or the grouping, within PP-1063's 20 s probe step budget. It
   cites the ledger entry and carries:
   - the structural finding: classes cannot be narrower than their
     release-guard group;
   - the open directions: finer grouping with enough calibration
     repetitions per class; recording every repeat or a stall count;
     placing on more than one figure with narrower groups;
   - the copies' re-fetch deadline: about 2027-03-24 for
     `speed-calibration-ubuntu-2`, and late March 2027 for the E1
     experiments.
   It has `blocks: ["work-item:PP-1022"]`.
2. **Promote it**:
   `accelerator work sync --push-only --target <draft id> --dry-run`,
   then the same without `--dry-run`. Then fix any reference to its
   draft ID.
3. **Move the edge**:
   - PP-1022: replace this item in `blocked_by` and in Dependencies'
     "Blocked by" line with the follow-up's ID.
   - This item: drop `work-item:PP-1022` from `blocks`, and say in
     Dependencies that the follow-up took the edge over.
   - The ledger entry: set **Follow-up** to the follow-up's ID.
4. **Close**: this item's status becomes done (`/accelerator:update-work-item`),
   then `accelerator work sync --push-only --target <this item's ID>`,
   previewed first.

#### Success Criteria:

##### Automated Verification:

- [ ] PP-1022's `blocked_by` names the follow-up and not this item.
- [ ] This item's `blocks` does not name PP-1022.
- [ ] The follow-up's `blocks` names PP-1022, its `parent` is PP-1014,
      and its body cites the ledger entry.
- [ ] `accelerator corpus frontmatter validate --file <each edited work item>`
      exits 0.
- [ ] The calibration file's sha256 is unchanged.
- [ ] `mise run` exits 0.

##### Manual Verification:

- [ ] Linear shows PP-1022 blocked by the follow-up and not by this item.

---

## Path B: A Candidate Qualifies (Conditional; Not Taken Under the Recorded Evaluation)

Each phase lands on its own with `mise run` green. Tests are written first
and seen failing. Fixture tests build repetitions with
`calibration_doubles.py`'s `repetition_job` and an explicit
figure/lowest/highest helper, since `part_figure` gives only symmetric
spreads.

### Phase 2B: The Calibration File Names a Classifying Measure

**Tests first** (`tests/unit/tasks/shared/ci_timing/test_calibration_file.py`):

- A version-2 file with one or two placing figures loads into a
  `CalibrationEntry` whose `classifying_measure` holds each
  `PlacingFigure` (part, guard band rule, band, classes).
- A version-2 file is refused when its class names or order differ
  between placing figures, or when a figure's spans are unordered or not
  apart.
- A `format_version = 1` file loads every stratum as a stale entry,
  reading only `os` and `cpus`, and is not refused.
- Writing an entry into a version-1 file regenerates it at version 2,
  and the result names the stale strata dropped. A round trip is exact.

**Code**: `calibration_file.py` gains `GuardBandRule` (StrEnum),
`PlacingFigure`, `ClassifyingMeasure`, `StaleEntry` and the version-2
keys (D9), and `CALIBRATION_FORMAT_VERSION` becomes 2.
`strict_toml.py` is unchanged.

### Phase 3B: Placement on Every Placing Figure, and Stale Strata

**Tests first** (`test_speed_classes.py`, `test_comparison.py`):

- A job inside one class's span on every placing figure is placed there.
- A job in the fast class's span on one figure and the slow class's on
  another is left out as **placing figures disagree**. Its `NotPlaceable`
  record carries every placing figure.
- PP-1063's placement cases pass, rebuilt on the new entry shape.
- A stale stratum places every reported job in `every runner
  (uncalibrated)`, the document has `stratum_uncalibrated` true and
  `recalibration_needed` true, and the report asks for recalibration.
- `test_a_regression_in_one_judged_class_rejects_naming_it`, the
  failed-task and test-count guard cases pass unchanged apart from their
  fixtures.

**Code**: `speed_classes.py` gains `SpeedLeftOutReason.PLACING_FIGURES_DISAGREE`,
and `NotPlaceable` carries placing figures. `CalibrationSource` names the
measure. The protocol gains `recalibration_needed`, which
`_SpeedPlacement.recalibration_needed` ORs in. The comparison document's
`schema_version` rises to 3.

### Phase 4B: Calibrate by the New Rule

**Tests first** (`test_speed_calibration.py`, `test_calibrate_speed_task.py`,
goldens):

- The item's stall fixture holds with an all-core band below 0.05 s:
  20 warm repetitions in two groups of 10, all-core figures 0.1 s apart
  with repeats −0.01/+0.01 s except two at +0.29 s, and other placing
  figures 0.03 s apart with repeats ±0.005 s.
- The item's ±0.02 s fixture, with figures 0.03 s apart, fails and
  writes no entry.
- Both fixtures report each placing figure's band and each gap as a
  multiple of twice its band. A one-group fixture reports bands and says
  there is no adjacent gap.
- Every band is at least the largest figure-less-lowest.

**Code**: `speed_calibration.py` computes each placing figure's band by
its rule and separation per figure, and holds only when every figure
separates. `calibration_report.py` changes its wording, and the goldens
are regenerated.

### Phase 5B: Recalibrate Ubuntu and Record the Evidence

- Re-fetch `speed-calibration-ubuntu-2`'s copies, then
  `measure:calibrate-speed --experiment speed-calibration-ubuntu-2 --os ubuntu --offline --copies <root> --run 51554964779 --run 51554964640 --write`.
- **Tests first**: an evidence task that loads the saved copies (skipped
  with a reason when absent, and never committed) and judges the
  following:
  - `e1-release-guard-ubuntu-2` on every task figure and the job;
  - the A/A arms;
  - the held-out `e1-release-guard-ubuntu-without-lane`, judged only
    after this plan's evaluation commit;
  - the injected `build:server:dev` rises from 1% to 10%.
  It asserts the item's evidence ACs.
- Add the ledger entry under "Runner speed calibrations" with both
  calibrations' verdicts and left-out counts, the smallest rejected rise,
  the rejected candidates, the new sha256, and the macOS statement
  computed from `e1-release-guard-macos-2` to `-5`.

### Phase 6B: Document the Measure

- `tasks/README.md` documents the classifying measure, its guard band,
  why single-core alone was replaced, the macOS statement and when to
  recalibrate.
- Then the promotion notes on PP-1022, PP-1043, PP-1065 and PP-1068 that
  the item lists.

---

## Testing Strategy

### Unit Tests:

- Path A adds none, as no code changes. The existing suite must stay
  green (`mise run`).
- Path B's are listed per phase above, all written red first.

### Integration Tests:

- Phase 1's evaluation, run against saved copies, is the integration
  check of the choice. Its control row ties it to the comparison the
  ledger recorded.

### Manual Testing Steps:

1. Run Phase 1's command and compare the output with the recorded
   table.
2. After Phase 4A, open PP-1022 and the follow-up in Linear and check
   the Blocks relation.

## Performance Considerations

The evaluation reads 13 saved runs and judges about 90 comparisons in
about 6 s.

## Migration Notes

Path A changes no data shape. Under Path B, the version-1 file is read as
stale until recalibrated (D8).

## References

- Original work item: `meta/work/drafts/draft-g3rqsw-classify-runner-speed-on-what-job-time-actually-depends-on.md`
- Work item review: `meta/reviews/work/draft-g3rqsw-classify-runner-speed-on-what-job-time-actually-depends-on-review-1.md`
- Codebase research: `meta/research/codebase/2026-12-26-draft-g3rqsw-classifying-runner-speed-on-what-job-time-depends-on.md`
  (appendix: the evaluation script)
- PP-1063 plan: `meta/plans/2026-12-23-PP-1063-judge-experiment-arms-within-a-measured-runner-speed-class.md`
- Ledger: `meta/measurements/PP-1014-experiment-ledger.md`, "Runner
  speed calibrations"
