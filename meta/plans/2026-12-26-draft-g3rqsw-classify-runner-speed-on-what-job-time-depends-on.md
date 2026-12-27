---
type: "plan"
id: "2026-12-26-draft-g3rqsw-classify-runner-speed-on-what-job-time-depends-on"
title: "Classify Runner Speed on What Job Time Actually Depends On Implementation Plan"
date: "2026-12-26T18:34:08+00:00"
author: "Toby Clemson"
producer: "create-plan"
status: "done"
work_item_id: "work-item:PP-1075"
parent: "work-item:PP-1075"
derived_from: ["codebase-research:2026-12-26-draft-g3rqsw-classifying-runner-speed-on-what-job-time-depends-on"]
relates_to: ["plan:2026-12-23-PP-1063-judge-experiment-arms-within-a-measured-runner-speed-class"]
tags: ["build-system", "ci", "measurement", "experiments", "speed-classes"]
revision: "ef0e7118826bb8e3efca8c87e8e4101199cc59d1"
repository: "accelerator"
last_updated: "2026-12-26T19:04:25+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---

# Classify Runner Speed on What Job Time Actually Depends On Implementation Plan

## Overview

The work item (`meta/work/PP-1075-classify-runner-speed-on-what-job-time-actually-depends-on.md`)
asks for a classifying measure, built from figures the record already
holds, that stops the false rejection E1 met inside PP-1063's fast class
while still catching a real regression. Its Requirement 1 makes the
choice the first phase: judge every candidate offline against the
**(selection)** criteria, and record the results here before any commit
that adopts a measure.

That evaluation has been run (Phase 1, results below). **No candidate
qualifies**, and that includes three regrouping candidates added at plan
review. So this plan carries out the item's negative path
(Requirement 5):

- record the search in the ledger;
- add a one-sentence README pointer;
- hand the search, and PP-1022's Blocks edge, to a follow-up item under
  PP-1014;
- close the item as done.

The calibration file and every other file under `tasks/` stay unchanged.

The adopting path (Path B) is kept as conditional phases. They run only if
a re-run of Phase 1 finds a candidate meeting every selection criterion,
S3 included, which requires the calibration copies to be re-fetched
first. Path A and Path B are mutually exclusive, and Phase 1's gate
chooses between them.

`<item-id>` below means this item's tracker ID. The item is promoted
from `draft-g3rqsw` before Path A starts (Phase 1, step 0), so every
permanent reference names the tracker ID.

## Current State Analysis

From the research document
(`meta/research/codebase/2026-12-26-draft-g3rqsw-classifying-runner-speed-on-what-job-time-depends-on.md`):

- **Calibration.**
  - Warm repetitions are grouped by release-guard time, with a gap of
    more than 10% starting a new group (`speed_groups`,
    `tasks/shared/ci_timing/speed_calibration.py:286`).
  - Each part's guard band is its widest highest-less-lowest spread
    (`guard_band`, `:299`).
  - A part separates the groups when every adjacent gap exceeds twice
    its band (`:332`).
  - A class span is the group's observed span widened by the band
    (`_classes`, `:395`).
- **The file** (`calibration_file.py`) is `format_version = 1`, with one
  `classifying_part` and one `guard_band_seconds` per stratum. Any other
  version is refused (`load_calibration_file`, `:218`).
- **Placement** reads one figure (`_placed_by_figure`,
  `speed_classes.py:173`). An entry calibrated on another probe leaves
  every job out and sets `recalibration_needed` (`:159`, `:44`).
- **The record** keeps, per part, the figure (`median_low` of 5
  repeats), the lowest repeat and the highest repeat (`record.py:238`).
- **Saved copies.**
  - `e1-release-guard-ubuntu-2`'s and
    `e1-release-guard-ubuntu-without-lane`'s saved copies are under
    `workspaces/e1-ubuntu-2/.accelerator-measure/ci/`.
  - No copy of `speed-calibration-ubuntu-2` is saved anywhere.
  - This branch's ledger (`meta/measurements/PP-1014-experiment-ledger.md`,
    "speed-calibration-ubuntu-2: holds") tabulates every repetition's
    figure, lowest and highest on all three parts, with release-guard
    time and warmth. Those are exactly calibration's inputs.
  - This branch's ledger has no E1 entries; they are on PP-1043's
    branch.
- **The calibration file in force** has sha256
  `f2f1c4dbc6fc9a0201ec8f2712ea55085f2a7618e56e4d7e44e92e2c6d046ad2`.
- **PP-1022** does not yet name this item. The item's Dependencies say
  promotion adds it to PP-1022's `blocked_by` and to PP-1014's "Tooling
  and preconditions" children, and adds notes to PP-1065 and PP-1068.

## Desired End State

Path A, the path the recorded evaluation selects:

- `tasks/shared/ci_timing/runner_speed_calibration.toml`'s sha256 is
  still `f2f1c4dbc6fc9a0201ec8f2712ea55085f2a7618e56e4d7e44e92e2c6d046ad2`.
- Under `tasks/`, only `tasks/README.md` changes, and only by one added
  pointer sentence.
- `meta/measurements/PP-1014-experiment-ledger.md` has a "Classifying
  measure search" template and a "Classifying measure searches" section.
  That section holds this search's entry, which carries:
  - every candidate with its measured values and each selection
    criterion it failed;
  - the calibration in force;
  - the source runs;
  - a reproduction that can be used on its own, with its deadline;
  - the follow-up.
- A follow-up work item under PP-1014 owns the search. It may change the
  probe, the record, the grouping or the experiment design, it has an
  exit condition, and it cites the entry.
- The Blocks edge has moved:
  - PP-1022's `blocked_by` and Dependencies name the follow-up and not
    this item;
  - this item's `blocks` no longer names PP-1022;
  - the follow-up's `blocks` does;
  - PP-1014's "Tooling and preconditions" list carries the follow-up.
- This item's status is done, and `mise run` exits 0.

### Key Discoveries:

- **Fixed grouping.** A class is its calibration group's observed span
  widened by the band (`speed_calibration.py:395`), and the groups come
  from release-guard time (`:286`). With the grouping fixed, a
  classifying measure can move class boundaries between groups and widen
  classes, but never make a class narrower than its group.
- **Any grouping.** The calibration's all-core figures from 0.6901 to
  0.8234 s have no adjacent gap above 0.0526 s, twice the smallest band
  the floor admits. The E1 arms' fast-class all-core medians are
  0.7328 s and 0.7847 s, both in that run. So any classification whose
  boundaries stay outside the probe's noise puts most of both arms' fast
  runs in one class. This is why regrouping on the all-core figure (G1)
  still names the pre-lane tasks.
- **Same placement as today.** K1 places every E1 run as K0 does,
  except two baseline runs in the slow region:
  - rep 24 is slow under K0 and beyond the spans under K1;
  - rep 25 is the reverse.

  Fast-class membership is identical. The slow-class swap is why K1's
  smallest rise named everywhere is 9% against K0's 10%.
- **Evaluation seam.** The `RunnerSpeedClassification` protocol
  (`speed_classes.py`) lets any classification be passed to
  `compare_arms`. The candidates were judged by the repository's own
  comparison.

## What We're NOT Doing

- Changing the probe, its contract line, the record, the 5% / 2 s rule,
  the 5-runs-per-class threshold or the overall verdict.
- Shipping a grouping change. The regroupings G1–G3 were evaluated
  (P10). None qualifies, and the follow-up owns further grouping work.
- Judging `e1-release-guard-ubuntu-without-lane` under any new
  calibration on Path A. None exists, so the hold-out is kept.
- Any GitHub request. Path A judges everything from the saved copies and
  the ledger table.
- The macOS statement and the README documentation of a new measure.
  Requirements 3 and 6 ask for them only when a measure ships (Path B).
- Normalising timings by a probe figure, which is out of scope in the
  item.

## Implementation Approach

Phase 1 is the gate:

- Promote the item first.
- Re-run the evaluation script recorded in the research document's
  appendix, at a named revision.
- Diff its output against the committed expected output. The control
  (K0) must match first: it reproduces the committed calibration and the
  ledger's recorded E1 verdicts.

If no candidate meets every selection criterion, Path A (Phases 2A–4A)
runs. A candidate counts as qualifying only when S1, S2, S3 and S4 are
all measured as met. S3 needs the calibration copies re-fetched before
about 2027-03-24. Only then does Path B (Phases 2B–6B) run, and this
plan is updated with that candidate's row first.

Path A ships no production code. Each of its phases therefore starts
from a precise check that fails before the change and passes after it.
Path B is strict TDD: every behaviour starts as a failing test.

## Planning Decisions

- **P1. Candidates.** Each is computable from figure, lowest and highest,
  as Requirement 1 demands. K0 is the control (in force):
  single-core with the widest spread band.

  | id | placing figures | band rule |
  | --- | --- | --- |
  | K1 | all-core | largest figure-less-lowest |
  | K2 | all-core | median spread |
  | K3 | all-core | trimmed widest spread (the widest dropped) |
  | K4 | all-core | median spread floored at largest figure-less-lowest |
  | K5 | all-core and single-core | K1's rule on each |
  | K6 | all-core and single-core | K4's rule on each |
  | K7 | all-core and single-core | widest spread on each |

  Memory is not a candidate, because its groups overlap by 0.0888 s
  whatever its band. No trimmed or quantile all-core band can qualify.
  To pass S1 a band must lie in [0.0263, 0.02725) s, and no
  per-repetition spread falls there (the nearest are 0.0215 and
  0.0279 s). Any rule that lands in that interval gives classes
  essentially identical to K1's.
- **P2. Calibration inputs come from the ledger table**, not run copies.
  No copy of `speed-calibration-ubuntu-2` is saved, and its ledger entry
  holds every input calibration reads, to the record's four decimals.
  The control reproduces the committed calibration exactly.
- **P3. Reading of "every candidate's result on each criterion".** A
  criterion that cannot be judged for a candidate is recorded with its
  reason:
  - S3 is "not evaluated: no saved copy of the A/A runs", for every
    candidate.
  - S2 and S4 are "not judged: the calibration does not hold" for the
    candidates whose calibration does not hold (K3, K7, G2, G3).
  - A candidate whose calibration holds but which fails S1 only on the
    band floor (K2) is still judged on S2 and S4, for the record.

  Neither can change the outcome, because a candidate must meet every
  criterion and each already fails S1 or S2. Re-fetching for S3 would
  break the zero-request rule for no decision value. It is required
  before Path B's gate. The ledger entry states this reading.
- **P4. "Placing figures disagree" is counted apart from unclassified.**
  A job with a figure outside every span is unclassified. No E1 job
  disagreed under K5 or K6. Their coverage loss is jobs outside every
  span on one figure, which leaves the slow class too thin.
- **P5. The README pointer** is one sentence. It names the ledger's path
  and is appended to the paragraph that defines the classifying part, in
  "Runner speed calibration".
- **P6. A new kind, with its own section.** The ledger allows entries
  only in their kind's section and no text outside a kind's fields. The
  search writes no calibration, so it is a new kind: a "Classifying
  measure search" template under "Templates", and a "Classifying measure
  searches" section after "Runner speed calibrations". The intro names
  the kind.
- **P7. Promotion order.** This item is promoted before Path A writes
  its ID (Phase 1, step 0). The follow-up is promoted before the edges
  move. Every permanent reference therefore names a tracker ID that sync
  can push as a Linear relation.
- **P8. Path B (conditional): old-version entries.**
  - A stratum of a file whose `format_version` is below the current one
    is read as a stale entry, from its identity keys (`os`, `cpus`)
    only.
  - Its jobs are left out with a new reason, "the stratum's speed classes
    were calibrated under an earlier calibration format". The reason
    sets `recalibration_needed`, as calibrated on another probe does.
    This follows the AC's "left out as uncalibrated" and the existing
    staleness pattern, and it avoids pooled judgement.
  - The identity keys are a cross-version contract. This file
    deliberately departs from the shared "regenerated, never upgraded"
    refusal.
- **P9. Path B (conditional): class-major file shape, version 2.**
  - Each stratum names `classifying_measure` and `why_this_measure`.
  - It holds one `[[stratum.placing_figure]]` per figure (`part`,
    `guard_band_rule`, `guard_band_seconds`).
  - It holds one `[[stratum.class]]` per class, with `name` and a span
    table keyed by part (observed and class span).
  - Name agreement across figures is therefore structural. Order and
    apartness are checked per figure.
- **P10. Grouping candidates.** The item defines classes on PP-1063's
  speed groups, but plan review asked whether a regrouping computable
  from today's record could qualify. Three were evaluated:
  - G1: grouping on the all-core figure, split where the gap exceeds
    twice its band;
  - G2: release-guard grouping with a 5% gap, all-core K1 band;
  - G3: release-guard grouping with a 5% gap, single-core widest band.

  G1 holds but fails S2. G2 and G3 fail S1. The ledger entry records
  that the grouping was explored this far and no further. The follow-up
  owns anything beyond it.
- **P11. Path B's phases each land without degrading ubuntu.** Version 1
  stays readable as a one-figure measure until the phase that
  recalibrates ubuntu, which turns version 1 stale in the same change.

## Phase 1: Promote, Then Evaluate the Candidates Offline (the Gate)

### Overview

Promote this item, reproduce the evaluation from the saved records with
no request, check the control first, and confirm the committed expected
output. This decides the path.

### Steps

0. **Promote this item.**
   - Preview, then run,
     `accelerator work sync --push-only --target draft-g3rqsw`. If it
     fails with `E_COMMAND_TIMED_OUT`, retry once after 60 s. (Both
     tries timed out; promotion is pending, and `<item-id>` is
     `draft-g3rqsw` until it lands: D1. A sync on 2026-12-27 promoted it
     to PP-1075.)
   - Rewrite every `draft-g3rqsw` reference to `<item-id>`.
   - Make the promotion edits the item lists:
     - PP-1022's `blocked_by` and its Dependencies "Blocked by" line
       gain `<item-id>` (not done: the user decided on 2026-12-26 that
       PP-1022 is not edited here and that the follow-up does not block
       it; see Phase 4A);
     - PP-1014's "Tooling and preconditions" list gains `<item-id>`;
     - PP-1065 and PP-1068 gain their notes, worded for the recorded
       negative outcome. The ubuntu calibration, its report and its
       goldens stay unchanged, and the follow-up named in Phase 4A may
       change them.
   - Sync promotion rewrites the work item's references and keeps the
     draft ID in `aliases`. Artifact IDs and file names that merely embed
     `draft-g3rqsw` (this plan, the research document, the reviews) keep
     their names.
1. **Control first (red until it matches).**
   - Extract the script and the expected output from the research
     document's two appendices, at the research document's committed
     revision.
   - Run the script as its appendix shows, against this branch's ledger
     and a root holding `e1-release-guard-ubuntu-2`'s copies. Use the
     `e1-ubuntu-2` workspace's `.accelerator-measure/ci/`, or refill a
     root with `mise run measure:ci-run -- <run-id>` while GitHub keeps
     the logs.
   - `diff` the K0 block first. It must show:
     - band 0.0045 s;
     - classes 0.0474–0.0830 and 0.0881–0.1087 s;
     - fast 15/15 rejected, naming `build:cli:fixture-size` and
       `build:server:dev`;
     - slow 11/8 within noise;
     - 26/27 and 23/23 judged.

     That matches the committed calibration and
     `measure:compare-ci --offline --copies <root>`'s report (and
     PP-1043's ledger entry).
2. **Diff the whole output** against the expected output. They must be
   identical.
3. **Decide.**
   - No candidate meets every criterion, so Path A follows.
   - A candidate counts only when S1, S2 and S4 hold. For Path B it also
     needs S3 measured as met, after re-fetching the
     `speed-calibration-ubuntu-2` copies and adding an S3 judgement to
     the script.
   - If such a candidate exists, its row is added here and this plan is
     committed before any adopting commit.

### Recorded evaluation

**Calibration** (`speed-calibration-ubuntu-2`, 20 warm repetitions):
- Groups of 15 (fast) and 5 (slow).
- Adjacent gaps: all-core 0.0545 s, single-core 0.0141 s.
- Largest figure-less-lowest: all-core 0.0263 s (candidate rep 4),
  single-core 0.0013 s.

**E1** (`e1-release-guard-ubuntu-2`):
- Run IDs:
  - baseline: 51798493221, 51849294360, 51869748986, 51872390660,
    51951449280, 51952797404, 51958793032, 51963239081;
  - candidate: 51798492921, 51849294380, 51869748630, 51958792800,
    51963238524.
- Landed repetitions: 27 baseline, 23 candidate.
- Figure under test: `job:e1-release-guard-ubuntu-2 / ubuntu-latest`.
  The release-guard task figure gives the same class verdicts.

Selection criteria (the item's ACs marked **(selection)**):

- **S1**: `measure:calibrate-speed` holds; every gap is more than twice
  its band; every band is at least the largest figure-less-lowest.
- **S2**: at least 80% of each arm's landed runs lie in judged classes;
  no judged class names a pre-lane task; the old calibration names one.
- **S3**: the A/A arms are judged; at least one class is judged; the
  verdict is not rejected.
- **S4**: +10% on the candidate's `build:server:dev` is rejected in
  every judged class, naming it.

| candidate | bands (s) | S1 holds; band ≥ floor; narrowest gap ÷ 2·band | S2 judged runs (b, c); pre-lane named | S3 | S4 | smallest rise named everywhere | tie-break: judged E1 runs; narrowest multiple | fails |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| K0 single-core, widest spread (control, in force) | 0.0045 | yes; yes; 1.567 | 26/27 (96%), 23/23 (100%); yes: `build:cli:fixture-size`, `build:server:dev` (fast) | not evaluated | yes | 10% | 49; 1.567 | S2 |
| K1 all-core, largest figure-less-lowest | 0.0263 | yes; yes; 1.036 | 26/27, 23/23; yes (same two, fast) | not evaluated | yes | 9% | 49; 1.036 | S2 |
| K2 all-core, median spread | 0.0247 | yes; **no** (0.0247 < 0.0263); 1.103 | 26/27, 23/23; yes (fast) | not evaluated | yes | 9% | 49; 1.103 | S1, S2 |
| K3 all-core, trimmed widest spread | 0.2996 | **no**; yes; 0.091 | not judged | not evaluated | not judged | not judged | not judged | S1 |
| K4 all-core, median spread floored | 0.0263 | yes; yes; 1.036 | 26/27, 23/23; yes (fast) | not evaluated | yes | 9% | 49; 1.036 | S2 |
| K5 all-core + single-core, largest figure-less-lowest | 0.0263; 0.0013 | yes; yes; 1.036 and 5.423 | 15/27 (56%), 15/23 (65%), slow too thin (9 b, 4 c), 0 disagree; yes (fast) | not evaluated | yes | 1% | 30; 1.036 | S2 (coverage and pre-lane) |
| K6 all-core + single-core, median floored | 0.0263; 0.0013 | yes; yes; 1.036 and 5.423 | as K5 | not evaluated | yes | 1% | 30; 1.036 | S2 (coverage and pre-lane) |
| K7 all-core + single-core, widest spread | 0.3116; 0.0045 | **no** (all-core 0.087); yes; 0.087 and 1.567 | not judged | not evaluated | not judged | not judged | not judged | S1 |
| G1 grouped on all-core; all-core, largest figure-less-lowest | 0.0263 | yes (5 groups: 3, 11, 1, 4, 1); yes; 1.036 | 9/27 (33%), 11/23 (48%); yes: `build:cli:dev`, `build:cli:fixture-size`, `build:server:dev` (class 2) | not evaluated | yes | 1% | 20; 1.036 | S2 (coverage and pre-lane) |
| G2 release-guard 5%; all-core, largest figure-less-lowest | 0.0263 | **no** (groups 1, 1, 13, 5; 0.464); yes; 0.464 | not judged | not evaluated | not judged | not judged | not judged | S1 |
| G3 release-guard 5%; single-core, widest spread | 0.0045 | **no** (0.111); yes; 0.111 | not judged | not evaluated | not judged | not judged | not judged | S1 |

Class spans of the candidates that hold:

- K1, K4, and the all-core figure of K5 and K6: fast 0.5547–1.0121 s,
  slow 1.0140–1.4265 s.
- K2: fast 0.5563–1.0105 s, slow 1.0156–1.4249 s.
- The single-core figure of K5 and K6: fast 0.0506–0.0798 s, slow
  0.0913–0.1055 s.
- G1: 0.5547–0.6584, 0.6638–0.8497, 0.9595–1.0121, 1.0140–1.0962 and
  1.3739–1.4265 s.

Outcome: **no candidate qualifies**, so Path A follows. S2 rules out
every candidate that calibrates, because a judged class still names
pre-lane tasks. S1 rules out the rest.

### Success Criteria:

#### Automated Verification:

- [x] `diff` of the K0 block against the expected output is empty, and
      it is checked before any other block.
- [x] `diff` of the whole output against the expected output is empty.
- [x] The run makes no request. The copy source is
      `CopySource(root, writable=False)`, the read is `offline=True`,
      and the transport passed is `None`, so any request would raise.
- [ ] After step 0, `grep -rnE "work-item:draft-g3rqsw|draft-g3rqsw:|\bdraft-g3rqsw\b[^-]" meta/work meta/measurements tasks`
      finds references to the work item only in its `aliases`. Artifact
      IDs that embed the string are exempt. Not yet met: promotion is
      pending (D1), so every reference still names the draft ID, which
      resolves to the draft's file.

#### Manual Verification:

- [x] This plan, with the table, is committed before any commit that
      judges `e1-release-guard-ubuntu-without-lane` under a new
      calibration.

---

## Path A: No Candidate Qualifies

The **baseline** for every "only README changes" check is the parent of
Phase 2A's first commit, as it stands after any rebase onto PP-1043's
merge (`jj log -r '<phase 2A commit>-'`).

### Phase 2A: Record the Search in the Ledger

#### Overview

Add the kind, its section and its entry.

#### Changes Required:

**Tests first (red)**: `tests/unit/tasks/test_experiment_ledger.py`
pins the ledger's structure. Before the ledger is edited, the following
tests are changed and seen failing with
`mise run test:unit:tasks --filter experiment_ledger`:

- `FIELDS_BY_KIND` gains "Classifying measure search" and its eight
  fields, after "Runner speed calibration".
- `RECORD_SECTIONS` gains "Classifying measure searches", after "Runner
  speed calibrations".
- The opening-paragraph test's kinds gain "classifying measure search".
- A new test checks that a classifying measure search tabulates each
  candidate with the criteria it failed. Its Candidates field must hold
  a table whose header has a "fails" column, and every row must have a
  non-empty cell there.

That test file sits under `tests/`, not `tasks/`. The negative-path
criterion's "no file under `tasks/`" is unaffected.

**File**: `meta/measurements/PP-1014-experiment-ledger.md`

1. In the intro, add "each classifying measure search" to what the
   ledger records.
2. Under "Templates", after "Runner speed calibration", add:

   ````markdown
   ### Classifying measure search

   ```markdown
   #### <work item> classifying measure search: <qualified or no candidate qualifies>

   - **Work item**: <the work item that ran the search>
   - **Calibration in force**: <the calibration file's full sha256, its
     stratum, classifying part and guard band>
   - **Source experiments and runs**: <the calibration experiment and its
     run IDs, and each judged experiment with its run IDs per arm>
   - **Selection criteria**: <each criterion stated in full, and how a
     criterion that could not be judged for a candidate is recorded, with
     the reason>
   - **Candidates**: <a table with a row per candidate: its grouping,
     placing figures and guard band rule, its guard bands, its measured
     value on each selection criterion, and each criterion it failed, or
     none>
   - **Outcome**: <the chosen measure and why, or that none qualified and
     the criteria that ruled the candidates out>
   - **Reproduction**: <the script's and expected output's location and
     revision, the command, how to refill the copies, and the date until
     which GitHub keeps the logs>
   - **Follow-up**: <the work item that takes the search over, or none>
   ```
   ````

3. After "## Runner speed calibrations" and its entries, add
   "## Classifying measure searches". Under it, add
   `#### <item-id> classifying measure search: no candidate qualifies`,
   with each field filled from Phase 1:
   - **Calibration in force**:
     `f2f1c4dbc6fc9a0201ec8f2712ea55085f2a7618e56e4d7e44e92e2c6d046ad2`,
     ubuntu, single-core, 0.0045 s.
   - **Source experiments and runs**:
     - `speed-calibration-ubuntu-2`: 51554964779 and 51554964640, read
       from its ledger table;
     - `e1-release-guard-ubuntu-2`'s run IDs per arm, written out as in
       Phase 1.
   - **Selection criteria**: S1–S4 in full, and P3's reading.
   - **Candidates**: the K0–K7 and G1–G3 table.
   - **Outcome**: S2 ruled out every candidate that calibrates. Why:
     there is no noise-respecting gap where the E1 arms differ. Also
     state that the grouping was explored only as far as G1–G3.
   - **Reproduction**:
     - the research document's path, and its "Appendix: the evaluation
       script" and "Appendix: the expected output";
     - the code revision the script runs against: the jj change that
       holds those appendices, replaced by its commit on `main` once the
       branch merges, since a rebase rewrites commit IDs;
     - a note that the script uses internal APIs, so it is valid only at
       that revision;
     - the command;
     - `mise run measure:ci-run -- <run-id>` to refill the copies;
     - "reproducible until about 2027-03-24".
   - **Follow-up**: `pending`, filled in Phase 4A.

#### Success Criteria:

##### Automated Verification:

- [x] The entry has the template's eight labels, in order:
      `awk '/^#### <item-id> classifying measure search/{f=1;next} /^##/{f=0} f' meta/measurements/PP-1014-experiment-ledger.md | grep -o '^- \*\*[^*]*\*\*' `
      prints Work item, Calibration in force, Source experiments and
      runs, Selection criteria, Candidates, Outcome, Reproduction and
      Follow-up, once each.
- [x] The same range holds one Candidates table row for each of K0–K7
      and G1–G3, each with a non-empty "fails" cell.
- [x] `mise run test:unit:tasks --filter experiment_ledger` passes.
- [x] `mise run check` exits 0.

---

### Phase 3A: Point the README at the Ledger Entry

#### Changes Required:

**Check first (red)**:
`grep -c "classifying measure search" tasks/README.md` prints 0.

**File**: `tasks/README.md`, "Runner speed calibration". Insert
immediately after the sentence that ends "…ties going to the earlier
part (all-core first)." (mid-paragraph, before "Classes are named
fastest first"):

```markdown
Why ubuntu is still classified on single-core, and the other measures
judged on the probe's recorded figures, are recorded in
`meta/measurements/PP-1014-experiment-ledger.md`'s
`<item-id> classifying measure search` entry.
```

#### Success Criteria:

##### Automated Verification:

- [x] The check above prints 1.
- [x] `jj diff --from <baseline> --git tasks/README.md` adds only the
      pointer sentence's lines and removes none.
- [x] `jj diff --from <baseline> --name-only` lists no file under
      `tasks/` except `tasks/README.md`.
- [x] `shasum -a 256 tasks/shared/ci_timing/runner_speed_calibration.toml`
      prints `f2f1c4dbc6fc9a0201ec8f2712ea55085f2a7618e56e4d7e44e92e2c6d046ad2`.
- [x] `mise run check` exits 0.

---

### Phase 4A: Hand the Search to a Follow-Up and Close

#### Changes Required:

**Check first (red)**:
- PP-1022's `blocked_by` names `<item-id>`, which step 0 added.
- This item's `blocks` names PP-1022.
- No work item under PP-1014 other than this one cites the ledger entry.

1. **Create the follow-up** with `/accelerator:create-work-item`: a
   story under PP-1014, in the "Tooling and preconditions" group.
   - **Scope.** It owns finding a way to judge ubuntu arms under which
     E1's pre-lane tasks are not named. It is free to change the probe,
     its contract line, the record, the grouping or the experiment
     design, within PP-1063's 20 s probe step budget.
   - **Citations.** The ledger entry, and the finding that no
     noise-respecting gap exists where the arms differ.
   - **Directions, each with its cost in runs per class:**
     - recording every repeat, or a stall count, so the band can shrink;
     - larger calibrations that may show gaps;
     - finer classes, with the runs per arm they need for the
       5-per-class threshold;
     - designs beyond classes.
   - **Exit.** Either a qualifying classification, or a recorded decision
     on how PP-1022 proceeds with the known exposure.
   - **Deadline.** The copies' re-fetch deadline, about 2027-03-24.
   - **Edge.** `blocks: ["work-item:PP-1022"]`.
2. **Promote it.** Preview, then run,
   `accelerator work sync --push-only --target <draft id>`. Then rewrite
   any reference to its draft ID.
3. **Move the edge:**
   - PP-1022: replace `<item-id>` with the follow-up's ID in
     `blocked_by` and in Dependencies' "Blocked by" line.
   - This item: drop `work-item:PP-1022` from `blocks`. Its Dependencies
     say the follow-up took the edge over.
   - PP-1014: add the follow-up at the end of "Tooling and
     preconditions", after PP-1063 and this item. Its text says it comes
     before PP-1022's option comparisons, as PP-1063's entry does.
   - PP-1065 and PP-1068: their notes name the follow-up as the item
     that may change the calibration.
   - The ledger entry: set **Follow-up** to the follow-up's ID.
4. **Close.** Set this item's status to done
   (`/accelerator:update-work-item`). Then sync the follow-up, PP-1022,
   PP-1014, PP-1065, PP-1068 and this item with
   `accelerator work sync --push-only --target <id>`, previewing each
   first.

#### Success Criteria:

##### Automated Verification:

- [ ] PP-1022's `blocked_by` contains the follow-up's ID, and no PP-1022
      field names `<item-id>`. Superseded by D5: PP-1022 is not edited
      here, and no PP-1022 field names this item.
- [x] This item's `blocks` does not contain `work-item:PP-1022`.
- [ ] The follow-up's `blocks` equals `["work-item:PP-1022"]`.
      Superseded by D5: the follow-up has no `blocks`, and its
      `relates_to` names PP-1022.
- [x] The follow-up's `parent` is `work-item:PP-1014`.
- [x] The follow-up's body cites the ledger entry.
- [x] `grep -n "<follow-up id>" meta/work/PP-1014-*.md` finds its line.
- [x] `accelerator corpus frontmatter validate --file <each edited work item>`
      exits 0.
- [x] The calibration file's sha256 is unchanged.
- [x] `mise run` exits 0.

##### Manual Verification:

- [ ] Linear shows PP-1022 blocked by the follow-up and not by this item.
      Superseded by D5, and pending promotion (D1): Linear's token
      command timed out on every sync.

---

## Path B: A Candidate Qualifies (Conditional; Not Taken Under the Recorded Evaluation)

Path B runs only after Phase 1's gate passes with S3 measured as met.
Each phase lands on its own with `mise run` green. Ubuntu stays
classified throughout (P11). Tests are written first and seen failing.
Repetitions are built with `calibration_doubles.py`'s `repetition_job`
and a new explicit figure/lowest/highest helper, since `part_figure`
gives only symmetric spreads.

### Phase 2B: The Calibration File Holds a Classifying Measure

**Tests first** (`test_calibration_file.py`):
- A version-2 file with one or two placing figures loads its
  `ClassifyingMeasure` (placing figures with part, guard band rule and
  band) and its classes (a span per part).
- A version-2 file is refused when a class lacks a span for a placing
  figure, or when a figure's spans are unordered or not apart.
- A version-1 file still loads, as a one-figure measure whose
  `guard_band_rule` is widest spread.
- A version-2 round trip is exact.

**Code**: `calibration_file.py` gains `GuardBandRule`,
`PlacingFigure`, `ClassifyingMeasure`, the class-major version-2 shape
(P9) and the version-1 reader. `CALIBRATION_FORMAT_VERSION` becomes 2
for writing.

### Phase 3B: Placement on Every Placing Figure

**Tests first** (`test_speed_classes.py`, `test_comparison.py`,
`test_compare_ci_golden.py`):
- A job inside one class's span on every figure is placed there.
- A job in different classes' spans on two figures is left out as
  **placing figures disagree**, and `NotPlaceable` carries every placing
  figure.
- A job inside a span on one figure and outside every span on the other
  is left out as unclassified, with its nearest spans.
- PP-1063's placement cases pass, rebuilt on the new entry shape.
- `test_a_regression_in_one_judged_class_rejects_naming_it`, the
  failed-task cases and the test-count guard cases pass, with only their
  fixtures changed.
- The comparison document is schema version 3, and the golden is updated.

**Code**: `speed_classes.py` gains `PLACING_FIGURES_DISAGREE`, a
multi-figure `NotPlaceable`, and a `CalibrationSource` that names the
measure.

### Phase 4B: Calibrate by the New Rule

**Tests first** (`test_speed_calibration.py`,
`test_calibrate_speed_task.py`, report goldens):
- The item's stall fixture holds, with an all-core band below 0.05 s.
- The item's ±0.02 s fixture fails and writes no entry.
- Both fixtures report each placing figure's band, and each gap as a
  multiple of twice the band. A one-group fixture reports the bands and
  says there is no adjacent gap.
- A lopsided fixture, where the median spread falls below the largest
  figure-less-lowest, gives a band equal to the floor.

**Code**: `speed_calibration.py` computes each figure's band by its rule
and its separation per figure, and holds only when every figure
separates. `calibration_report.py` changes its wording, and the goldens
are regenerated.

### Phase 5B: Recalibrate Ubuntu, Turn Old Versions Stale, Record the Evidence

**Tests first:**
- A file whose version is below the current one is read as stale
  entries from `os` and `cpus` (P8). Every job of that stratum is left
  out as calibrated under an earlier calibration format, and
  `measure:compare-ci` sets `recalibration_needed` and asks for
  recalibration.
- Writing into such a file regenerates it at the current version and
  names the stale strata dropped.
- `test_committed_calibration.py` checks each placing figure. Class spans
  equal observed spans widened by that figure's band, spans are ordered
  and apart, and `classifying_measure` and `why_this_measure` are
  non-empty.
- Small committed fixtures reproduce the pre-lane false rejection under
  the old shape, its absence under the new one, and the injected rise,
  so CI runs the core of the evidence.

**Steps:**
- With the re-fetched copies, run
  `measure:calibrate-speed --experiment speed-calibration-ubuntu-2 --os ubuntu --offline --copies <root> --run 51554964779 --run 51554964640 --write`.
- Add an explicit offline evidence task. It fails, rather than skips,
  when the copies are missing. It judges:
  - `e1-release-guard-ubuntu-2` on every task figure and the job;
  - the A/A arms;
  - the held-out `e1-release-guard-ubuntu-without-lane`, only after this
    plan's evaluation commit;
  - injected `build:server:dev` rises from 1% to 10%.

  It asserts the item's evidence ACs. Its full output goes into the
  ledger entry.
- The ledger entry under "Runner speed calibrations" records:
  - both calibrations' verdicts and left-out counts;
  - the smallest rejected rise;
  - the rejected candidates;
  - the new sha256;
  - the macOS statement, with its inputs (warm count and groups observed
    for `e1-release-guard-macos-2` to `-5`), so each of Requirement 3's
    three branches can be checked.

### Phase 6B: Document the Measure

- `tasks/README.md` documents:
  - the classifying measure;
  - its guard band;
  - why single-core alone was replaced;
  - the macOS statement, checked equal to the ledger's by grep;
  - when to recalibrate.
- Add the notes the item lists on PP-1022 and PP-1043.

---

## Testing Strategy

### Unit Tests:

- Path A changes no production code. Its one test change is the
  ledger-structure tests in `tests/unit/tasks/test_experiment_ledger.py`
  (Phase 2A), written red first. The rest of the suite must stay green
  (`mise run`).
- Path B's tests are listed per phase above, all written red first.

### Integration Tests:

- Phase 1's evaluation is the integration check of the choice. It runs
  against saved copies, is diffed against the committed expected output,
  and is tied by its control to the comparison the ledger recorded.

### Manual Testing Steps:

1. Run Phase 1's command and diff its output.
2. After Phase 4A, open PP-1022 and the follow-up in Linear and check the
   Blocks relation.

## Performance Considerations

The evaluation reads 13 saved runs and judges about 110 comparisons in
about 6 s.

## Migration Notes

Path A changes no data shape. Under Path B, version-1 files stay readable
until Phase 5B, which turns them stale in the same change that
recalibrates ubuntu (P11).

## References

- Original work item: `meta/work/PP-1075-classify-runner-speed-on-what-job-time-actually-depends-on.md`
- Work item review: `meta/reviews/work/draft-g3rqsw-classify-runner-speed-on-what-job-time-actually-depends-on-review-1.md`
- Codebase research: `meta/research/codebase/2026-12-26-draft-g3rqsw-classifying-runner-speed-on-what-job-time-depends-on.md`
  (appendices: the evaluation script and its expected output)
- Plan review: `meta/reviews/plans/2026-12-26-draft-g3rqsw-classify-runner-speed-on-what-job-time-depends-on-review-1.md`
- PP-1063 plan: `meta/plans/2026-12-23-PP-1063-judge-experiment-arms-within-a-measured-runner-speed-class.md`
- Ledger: `meta/measurements/PP-1014-experiment-ledger.md`

## Decision Log

Kept by implement-plan as this plan was implemented: each choice a
reasonable engineer could have made differently. Not a phase. Entries are
append-only; a changed decision is a new entry that supersedes the old.

### D1: Go on under the draft ID while promotion is pending

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: wait for Linear before writing the item's ID anywhere
  (planning decision 7)
- **Why**: `accelerator work sync --push-only --preview --target
  draft-g3rqsw` failed twice with `E_COMMAND_TIMED_OUT` on
  `linear.token_cmd`, 60 s apart, on 2026-12-26. The draft ID resolves to
  the draft's file, and promotion rewrites every reference to it and keeps
  it in `aliases`, so writing it does not leave a reference dangling.
- **Cost**: the ledger entry, the README pointer and PP-1014's list name
  `draft-g3rqsw` until a sync promotes the item, and no Linear relation
  exists until then.
- **Enforced at**:
  `meta/work/PP-1075-classify-runner-speed-on-what-job-time-actually-depends-on.md`
  — `id: "draft-g3rqsw"`
- **Pinned by**: none; the next `accelerator work sync` promotes the item

### D2: A classifying measure search is a ledger kind with its own section

- **Decided in**: plan (planning decision 6)
- **Status**: active
- **Alternatives**: notes under the `speed-calibration-ubuntu-2`
  calibration entry
- **Why**: the ledger allows an entry only in its kind's section and no
  text outside a kind's fields, and the search writes no calibration.
- **Cost**: a ninth template and a seventh record section to keep in step
  with the structure tests.
- **Enforced at**:
  - `meta/measurements/PP-1014-experiment-ledger.md` — `### Classifying measure search`
  - `meta/measurements/PP-1014-experiment-ledger.md` — `## Classifying measure searches`
  - `tests/unit/tasks/test_experiment_ledger.py` — `"Classifying measure search": [`
- **Pinned by**:
  - `tests/unit/tasks/test_experiment_ledger.py::test_each_template_names_the_fields_of_its_kind`
  - `tests/unit/tasks/test_experiment_ledger.py::test_the_records_follow_the_templates_in_a_section_per_kind`
  - `tests/unit/tasks/test_experiment_ledger.py::test_a_classifying_measure_search_tabulates_each_candidate_with_its_fails`

### D3: A criterion that cannot be judged is recorded with its reason

- **Decided in**: plan (planning decision 3)
- **Status**: active
- **Alternatives**: re-fetch the A/A copies to judge S3 for every
  candidate
- **Why**: every candidate already fails S1 or S2, so S3 cannot change
  the outcome, and a re-fetch would break the search's zero-request rule
  for no decision value.
- **Cost**: the entry carries no S3 value; Path B would need the re-fetch
  before its gate.
- **Enforced at**: `meta/measurements/PP-1014-experiment-ledger.md` —
  `a criterion that could not be judged is recorded with its reason`
- **Pinned by**: the research document's expected output, which the
  evaluation reproduced exactly

### D4: The README pointer closes the classifying part's paragraph

- **Decided in**: implementation
- **Status**: active
- **Alternatives**: insert it mid-paragraph, straight after "ties going
  to the earlier part (all-core first).", as Phase 3A's step placed it
- **Why**: a mid-line insertion rewraps the line it splits, so the diff
  would remove a line, against the criterion that the README only gains
  the pointer's lines; the paragraph's end keeps planning decision 5's
  placement in the paragraph that defines the classifying part.
- **Cost**: the pointer follows the class-span definition rather than the
  sentence naming the classifying part.
- **Enforced at**: `tasks/README.md` — `` `draft-g3rqsw classifying measure search` entry.``
  PR #346's review renamed the entry `ubuntu against
  speed-calibration-ubuntu-2`.
- **Pinned by**: `jj diff --from <baseline> --git tasks/README.md`, which
  adds four lines and removes none

### D5: The follow-up does not block PP-1022, and PP-1022 is not edited here

- **Decided in**: implementation (the user's decision of 2026-12-26)
- **Status**: active
- **Alternatives**: move the Blocks edge from this item to the follow-up,
  as Phase 4A and the item's Requirement 5 planned
- **Why**: PP-1022's expected saving, about 30% (100–130 s per ubuntu run
  in the without-lane experiment, accepted in both classes), is far
  larger than the differences under about 10% that speed classes cannot
  yet judge, and another workspace owns PP-1022's item.
- **Cost**: PP-1022's comparisons run with the known exposure; its design
  note must state it, which this workspace records but cannot write.
- **Enforced at**:
  - `meta/work/PP-1075-classify-runner-speed-on-what-job-time-actually-depends-on.md`
    — `- Blocks: none. This item blocked PP-1022, whose option comparisons on`
  - `meta/work/PP-1076-make-the-runner-speed-probe-separate-multi-core-speed.md`
    — `- Blocks: none. PP-1022 proceeds without waiting for this item, by the`
  - `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
    — `PP-1076: Make the runner-speed probe separate multi-core speed`
- **Pinned by**: none; the next sync pushes PP-1022's relations as the
  items state them
