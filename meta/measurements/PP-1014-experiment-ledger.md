# PP-1014 experiment ledger

Every iteration of every PP-1014 improvement loop is recorded here: its
hypothesis, predicted saving and falsifier, the experiment's run IDs per
arm, the decision with its measured saving and, for a merged change, the
post-merge comparison. The ledger also records each gate change, each stage
or loop closed below target, each child abandoned by the user's decision,
each runner speed calibration and each runner speed probe check. The
comparisons, measured savings and calibrations come from PP-1020's CI
timing tool; this ledger only records them.

Append entries to the section for their kind, copying the kind's template
below and filling in every field. In a Gate change entry, replace each
list field's placeholder with nothing and its example with your items, one
sub-bullet each on a single line however long, every test as its reference
text and every check as its key text from `PP-1014-baseline-inventory.json`;
or replace both with `none` after the colon. An Iteration entry may end
with notes after its fields, as its template shows: the evidence its
fields rest on, as a list. No other kind's entry carries text outside its
fields.

## Templates

### Iteration

```markdown
#### <experiment slug>: <one-line summary>

- **Loop or stage**: <the improvement loop or pipeline stage>
- **Hypothesis**: <what the change does and why it should save time>
- **Predicted saving**: <the saving expected, per job and stratum>
- **Falsifier**: <the measurement that would show the hypothesis wrong>
- **Experiment slug**: <slug of the ci-experiment/<slug>/<arm>/<attempt>
  branches>
- **Base commit**: <the main commit both arms were pushed from>
- **Run IDs per arm**:
  - baseline: <run IDs>
  - candidate: <run IDs>
- **Decision**: <accepted, rejected or pending, from the CI timing tool's
  comparison>
- **Measured saving**: <the saving the CI timing tool measured>
- **Pull request**: <the pull request that merged the change, or none>
- **Post-merge comparison**: <the CI timing tool's comparison after merge,
  or not merged>
- **Status**: <open, or complete once the decision and, if the change
  merged, the post-merge comparison are recorded>

Notes: <optional; the evidence the fields rest on, as a list>
```

### Gate change

```markdown
#### <gate>: <one-line summary>

- **Gate**: <the gate changed or removed>
- **Replaced by**: <what replaces it>
- **Baseline references removed**: <one item a line, `<reference>
  everywhere` or `<reference> in <pipelines>`, or none>
  - test:unit:tasks|macos|tests/unit/tasks/test_example.py::test_one in pull request
- **Baseline references replaced**: <one item a line per replacement,
  `<reference> by <replacement reference> everywhere` or `... in
  <pipelines>`, or none>
  - test:integration:example|ubuntu|example%20one by test:unit:tasks|ubuntu|tests/unit/tasks/test_example.py::test_two everywhere
- **Lanes removed from a pipeline**: <one item a line, `<leaf>|<os> on
  <every run|some runs> everywhere` or `... in <pipelines>`, or none>
  - test:unit:tasks|macos on some runs in pull request
- **Baseline checks removed**: <one item a line, `<check key>
  everywhere` or `<check key> in <pipelines or scheduled workflow
  files>`, or none>
  - ubuntu|task|lint:example in pull request
- **Baseline checks moved**: <one item a line per destination, `<check
  key> to <pipeline or scheduled workflow file> on <os>`, or none>
  - ubuntu|task|lint:example to runtime-pin-guard.yml on ubuntu
```

### Closure below target

```markdown
#### <stage or loop>: closed below target

- **Stage or loop**: <the stage or loop the user closed>
- **Target**: <its target>
- **Achieved**: <what was achieved>
- **Shortfall**: <the difference between the target and what was achieved>
```

### Abandoned child

```markdown
#### <work item>: abandoned

- **Work item**: <the child work item>
- **Reason**: <why it was abandoned>
- **User decision**: <the user's decision, and when it was made>
```

### Runner speed calibration

```markdown
#### <experiment slug>: <result>

- **Stratum and runner label**: <the stratum calibrated, and the runner
  label its repetitions ran on>
- **Probe checksum**: <the checksum every probe line carried>
- **Experiment slug**: <slug of the A/A experiment's branches>
- **Base commit**: <the main commit both arms were pushed from>
- **Run IDs per arm**:
  - baseline: <run IDs>
  - candidate: <run IDs>
- **Repetitions**: <a table with a row per repetition considered: its run
  ID, its probe figures with their lowest and highest, its release-guard
  figure, whether it was warm, and its group>
- **Cold count**: <the usable repetitions considered that were not warm>
- **Guard band per part**: <each part's guard band, in seconds>
- **Result**: <holds, one group observed, fails or too cold; too few warm
  yet is never recorded. On fails, the parts tried and how far each
  overlapped or fell short of twice its guard band>
- **Classifying part and why**: <the classifying part and why it was
  chosen, or none>
- **Status**: <committed with the calibration file's entry, or recorded
  only, for a result that writes none>
```

### Runner speed probe check

```markdown
#### <experiment slug>: <OS label>

- **OS label**: <the runner label the repetitions ran on>
- **Runner CPU count**: <the logical CPUs the runners reported>
- **Experiment slug**: <slug of the probe check's branches>
- **Run IDs**: <the runs read>
- **Repetitions**: <a row per repetition: its run ID, the checksum its
  probe line carried and its probe step time>
- **Pass criterion**: <at least 3 repetitions landed on runners of the OS
  label (on macOS, 3-CPU runners), each carrying the pinned checksum with a
  probe step of at most 15 s; met or not, and which repetitions fell
  short>
- **Status**: <passed, or pending with its follow-up work item>
```

## Iterations

#### aa3-check-cli: A/A run of `check-cli` on ubuntu, verifying the harness

- **Loop or stage**: the harness itself (PP-1015 Phase 9), before any
  improvement loop
- **Hypothesis**: a candidate identical to its baseline saves nothing, so
  the decision rule must not accept it; a rule that does is biased
- **Predicted saving**: none
- **Falsifier**: the CI timing tool's decision rule accepting the
  candidate, or reporting a regression
- **Experiment slug**: `aa3-check-cli`
- **Base commit**: `7b7fb0f6` (the merge of PR #322), as both base and
  candidate
- **Run IDs per arm**:
  - baseline: 50869219661 (attempt 1, reps 1–5)
  - candidate: 50869223385 (attempt 1, reps 1–5); 50872900408 (attempt 2,
    rep 6, the top-up)
- **Decision**: rejected. `measure:compare-ci --baseline 50869219661
  --candidate 50869223385 --os ubuntu --figure "job:aa3-check-cli /
  ubuntu-latest"` gave the verdict "within noise", with no regression, no
  failing candidate task and no figure not judged. The decision rule did
  not accept this A/A candidate, so no false acceptance was observed; one
  A/A sample cannot show that the rule has no bias. Adding the top-up
  run, `--candidate 50872900408`, compares 5 baseline repetitions with 6
  candidate ones and gives the same verdict, with the same job medians and
  minima, no regression and nothing not judged
- **Measured saving**: none judged. Job seconds over 5 repetitions per
  arm: baseline median 94.0, minimum 79.0, maximum 97.0; candidate median
  79.0, minimum 74.0, maximum 96.0. The identical candidate's job median
  was 15 s (about 16%) below the baseline's, a gap the rule judged noise
  on `check-cli`. `check-cli` runs lints only, so the comparison has no
  test-count figure; each of its 12 task figures was compared over 5
  values per arm, and `host:cpu-counts` was left out of every repetition
  because mise prints no "Finished in" line for it
- **Pull request**: none
- **Post-merge comparison**: not merged
- **Status**: complete

Notes, on 2026-12-21 (UTC) except step 8's and step 10's:

- Earlier attempts: two failed closed in the gate with `uv: command not
  found` before any repetition ran: `aa-check-cli` (runs 50765005041 and
  50765005104) and `aa2-check-cli` (runs 50794145018 and 50794144508).
  PRs #320 and #322 fixed the gate; `aa3-check-cli` is the first attempt
  to run end to end.
- Step 1, A/A on ubuntu: before the push, `gh cache list --ref
  refs/heads/main --key v0-rust` listed `check-cli`'s `main` entry
  `v0-rust-9c762c5e…-check-cli-Linux-x64-b1c81373-eaddbe4b`, last used at
  14:01 by `main`'s run for PR #322. `ci-experiment:push -- --slug
  aa3-check-cli --base main@origin --candidate main@origin --job check-cli
  --os ubuntu-latest` pushed both arms at 18:26:40 (runs 50869219661 and
  50869223385). Both gates passed and all 10 repetitions succeeded.
- Step 2, shape and overlap: each run has one gate job and 5 repetitions
  and no other job, and the `CI experiment` run is the only run on either
  branch, with no `Main` run. No real run was queued or in progress: every
  run on another branch had completed by 15:28:45, the last being
  `Runtime pin guard` run 50834145240 on `main`, and no other run was
  created until both arms had finished. Each arm's generated
  `ci-experiment.yml` sets `max-parallel: 2`, and each gate admitted its
  arm on attempt 1 (logs at 18:27:34 and 18:27:28). The arms overlap
  (baseline repetitions 18:27:44–18:32:26, candidate 18:27:35–18:31:37),
  and at most 4 repetition jobs were in progress at once, within the
  limit of 5.
- Step 3, names and CPU counts: all 12 attempt-1 job names follow
  `aa3-check-cli / <arm> / gate / attempt 1` and `aa3-check-cli / <arm> /
  ubuntu-latest / rep <n>`, and the top-up's 2 jobs, `aa3-check-cli /
  candidate / gate / attempt 2` and `aa3-check-cli / candidate /
  ubuntu-latest / rep 6`, follow them too, none of the 14 repeated. Each
  repetition's log, rep 6's included, reports "physical cores (psutil):
  2" and "logical CPUs (psutil): 4"; each gate's log, attempt 2's
  included, reports 4 logical CPUs. These are jobs that ran: a repetition
  skipped behind a failed gate keeps its unexpanded matrix name,
  `<slug> / <arm> / ${{ matrix.os }} / rep ${{ matrix.rep }}` (steps 7
  and 8), so the repetition name format is shown only for repetitions
  that ran.
- Step 4, restore without save: every repetition restored rust-cache's
  `main` key above with a full match and `save-if: false`, and
  mise-action's `main` key
  `mise-cli-v1-linux-x64-ubuntu26-2026.10.8-63676c17…` with `cache_save:
  false`. `gh cache list` shows no entry on any attempt's ref, none under
  `ci-experiment-`, and no entry anywhere in the repository created after
  14:02.
- Step 5, top-up: `ci-experiment:push -- --slug aa3-check-cli --arm
  candidate --repetitions 6` pushed
  `ci-experiment/aa3-check-cli/candidate/2` with rep 6 only (run
  50872900408; gate and rep 6 succeeded; no cache entry). The baseline
  was not re-run. A first try of this push was killed by the operator's
  own 110-second `timeout` while `jj git fetch` waited on GitHub over
  SSH, and pushed nothing.
  After the top-up, `ci-experiment:runs` lists `candidate/2` twice and
  counts 7 landed candidate repetitions, not 6, and the same push's dry
  run agrees: the history read counts the attempt once for its `@origin`
  bookmark and again for a stray `@git` bookmark. A plain push leaves no
  `@git` bookmark; this one was left by a race, in which another jj
  process's `jj log` imported git's refs while the push was still running
  and adopted the pushed ref before the harness forgot its local bookmark
  ([PP-1052](../work/PP-1052-count-a-topped-up-attempt-once-whatever-bookmarks-name-it.md),
  PR #325). The harness now names attempts only from bookmarks on
  `origin`, so it counts the attempt once. The over-count could only have
  made a later top-up push fewer repetitions than it should.
- Step 6, changed step: `ci-experiment:push -- --slug aa3-changed-step
  --base main@origin --job check-build-system --os ubuntu-latest
  --repetitions 1`, with a local candidate commit, never pushed itself,
  that adds a "Mark the changed-step experiment" step to
  `check-build-system` in `main.yml`, pushed attempt commits `02e63c73`
  (`ci-experiment/aa3-changed-step/baseline/1`) and `3d6e80cf`
  (`ci-experiment/aa3-changed-step/candidate/1`), and only the
  candidate's `ci-experiment.yml` holds the marker step. Baseline run
  50871088433 and candidate run 50871087817 both succeeded, and the
  candidate's repetition log shows the marker while the baseline's does
  not.
- Step 7, direct push with `actions: write`: the output of
  `ci-experiment:generate -- --slug aa3-direct-write --arm candidate
  --attempt 1 --job check-build-system --os ubuntu-latest
  --first-repetition 1 --last-repetition 1 --max-parallel 1`, with
  `actions: write` added to the repetition job, was pushed directly to
  `ci-experiment/aa3-direct-write/candidate/1` (commit `f7a986d7`, run
  50873464441). The gate failed with "grants actions: write or leaves the
  token at the repository default: ci-experiment.yml: check-build-system:
  grants actions: write", the repetition (`aa3-direct-write / candidate /
  ${{ matrix.os }} / rep ${{ matrix.rep }}`, 157026343366) was skipped,
  and the ref has no cache entry. `RunTracker.gate_reasons(157026105448)`
  returned `GuardRule.CAN_WRITE_OTHER_CACHES` with that message and
  nothing omitted.
  The gate failing is the result step 7 expects: the guard refused the
  grant before any repetition ran.
- Step 8, direct push while a pull-request run has a macOS job queued
  or running, refused by the gate: observed as the plan describes. The
  attempt `ci-experiment/aa3-direct-macos/candidate/1` (commit `56b76f87`,
  a generated one-repetition `check-build-system` workflow on
  `ubuntu-latest`) was pushed directly, outside `ci-experiment:push`, at
  01:54 UTC on 2026-12-22, while pull-request run 50948251182
  (`PP-1053-clear-the-parse5-advisory`) had its three macOS jobs queued or
  running (integration tests running from 01:50:36, unit tests queued
  until 01:55:36, E2E tests running). Run 50948930316 concluded
  `failure`: its gate job (157283203391) failed at 01:54:59 with the
  annotation `REAL_MACOS_JOB: a real run has a macOS job queued or
  running: 3 against a limit of 0 real macOS jobs queued or running`
  (and, alongside it, `REAL_JOB_QUEUED: 4m18s against a limit of 3m00s
  queued`), and its only repetition job (157283460086) was skipped, so
  nothing ran under the experiment. Skipped behind the failed gate, the
  repetition's matrix was never expanded: the run shows it as
  `aa3-direct-macos / candidate / ${{ matrix.os }} / rep
  ${{ matrix.rep }}`. `RunTracker.gate_reasons(157283203391)` returns
  both limits, `BudgetLimit.REAL_MACOS_JOB` with detail `3 against a
  limit of 0 real macOS jobs queued or running` and
  `BudgetLimit.REAL_JOB_QUEUED`, both transient, none omitted, so
  `ci-experiment:push` would read the refusal as a budget wait (exit 75).
- Step 9, ledger: this iteration records the A/A run IDs per arm and steps
  2–8's observations, step 8's added when it ran on 2026-12-22. At about
  23:37 UTC on 2026-12-21, `measure:ci-run` read runs 50869219661,
  50869223385 and 50872900408 into records, and the comparison above was
  re-run with the same verdict.
- Step 10, opt-in saving: deferred. D89 admits a saving push only while
  the repository's cache usage plus the experiments' 20 × 10^9-byte quota
  is within the limit, so usage must be at most 230 × 10^9 bytes of the
  250 GB limit. At 01:34 UTC on 2026-12-23, `actions/cache/usage` read
  266,683,214,668 bytes (560 entries) against `actions/cache/storage-limit`'s
  250 GB, so about 36.7 × 10^9 bytes must be freed, by PP-1017 or another
  tidy-up, before a saving push is admitted. This live check moves to the
  first of PP-1017, PP-1016 and PP-1028 to opt in to saving.
- Follow-up: a harness defect found after Phase 9, that a repetition that
  never ran is counted as landed, is PP-1062. It bears on how many
  repetitions a later top-up pushes, not on any observation recorded here.

#### e1-release-guard-ubuntu: where release-guard's time goes on ubuntu (PP-1043, E1)

- **Loop or stage**: Stage 1, tuning what exists; the release-guard lane
  of `test-integration` ([3], PP-1022)
- **Hypothesis**: the two LTO release builds themselves, not a cold
  cache, set `test:integration:release-guard`'s time
- **Predicted saving**: none (diagnostic). The research's figures: the
  lane takes about 1100 s on ubuntu (885–1242 s), while the last other
  integration task ends at 378–546 s
- **Falsifier**: more than half of either release build's elapsed time,
  split where the last unit other than the five seamed binaries
  finishes, going to third-party units, which a warm restore should have
  kept
- **Experiment slug**: `e1-release-guard-ubuntu`
- **Base commit**: `7b7fb0f6` (the merge of PR #322); the candidate is
  `138f6f90`, which only makes release-guard's cargo output and
  `--timings` reports reach the job log
- **Run IDs per arm**:
  - baseline: 50932548156 (attempt 1, reps 1–5), 50955231981 (attempt
    2, reps 6–10)
  - candidate: 50932548267 (attempt 1, reps 1–5), 50955231667
    (attempt 2, reps 6–10)
- **Decision**: diagnostic, not for merge. The perturbation comparison,
  `measure:compare-ci --os ubuntu --figure 'task:e1-release-guard-ubuntu
  / ubuntu-latest/test:integration:release-guard'`, gave rejected over
  attempt 1 (release-guard median 899.96 s → 1078.19 s) and rejected
  again over all four runs, 10 values per arm, every repetition on the
  same full-match `main` entry: release-guard 885.12 s → 1095.72 s, and
  15 other task figures more than 5% up, among them `build:server:dev`
  and `build:cli:fixture-size`; no failing task, nothing not judged, and
  the job's time (959 s → 1153 s) not named. As the repeat gave them
  again, the regressions are recorded as costs of the diagnostics, and
  the candidate's per-unit times are read as upper bounds. The runs also
  show two runner speed modes that every task follows, with the arms
  drawing them unequally (baseline 6 fast and 4 slow, candidate 3 and 7)
  and agreeing within each mode, so runner draw is the likelier cause;
  see PP-1043's Findings. The expected `crates:` rise did not occur: the
  lane compiled no third-party crate in either arm. The falsifier did
  not occur: no third-party unit compiled in either build
- **Measured saving**: none (diagnostic)
- **Pull request**: none
- **Post-merge comparison**: not merged
- **Status**: complete; findings in
  `meta/work/PP-1043-run-the-release-guard-timing-experiment-e1.md`,
  Findings, "ubuntu"

#### e1-release-guard-macos: where release-guard's time goes on 3-CPU macOS (PP-1043, E1)

- **Loop or stage**: Stage 1, tuning what exists; the release-guard lane
  of `test-integration` ([3], PP-1022)
- **Hypothesis**: the two LTO release builds themselves, not a cold
  cache, set `test:integration:release-guard`'s time
- **Predicted saving**: none (diagnostic). The research's figures: the
  lane takes 1448–1965 s on 3-CPU macOS, while the last other
  integration task ends at 915–985 s
- **Falsifier**: more than half of either release build's elapsed time,
  split where the last unit other than the five seamed binaries
  finishes, going to third-party units, which a warm restore should have
  kept
- **Experiment slug**: `e1-release-guard-macos`
- **Base commit**: `7b7fb0f6` (the merge of PR #322); the candidate is
  `138f6f90`, as for ubuntu
- **Run IDs per arm** (landed, 3 CPUs, full match on `main`'s
  `…-test-integration-Darwin-arm64-e4753c4d-6c8ce6eb`):
  - baseline: 50941781142 (attempt 1, rep 1)
  - candidate: 51106342399 (attempt 2, rep 2), 51170868779 (attempt 6,
    rep 6)
  - not landed: refused by the gate while real macOS jobs ran,
    51019499274 (candidate 1) and 51114887796 (baseline 2); cancelled
    by GitHub with no hosted macOS runner acquired, 51145425368,
    51153087570, 51160330197, 51167260402 and 51204712292 (baseline
    3–7) and 51149569193, 51156675625 and 51163841190 (candidate 3–5)
- **Decision**: pending: diagnostic, not for merge, with no
  perturbation comparison yet, as the arms hold 1 and 2 landed
  repetitions of the 5 each needs. `ci-experiment:push` counts the
  cancelled repetitions as landed, so it reports the targets met; the
  remaining repetitions must be pushed with `--repetitions` raised past
  its count until that defect is fixed. The falsifier did not occur in
  the two candidate repetitions: no third-party unit compiled
- **Measured saving**: none (diagnostic)
- **Pull request**: none
- **Post-merge comparison**: not merged
- **Status**: open until both arms hold 5 landed repetitions and the
  comparison is recorded; provisional findings in
  `meta/work/PP-1043-run-the-release-guard-timing-experiment-e1.md`,
  Findings, "macOS (3-CPU)"
## Gate changes

## Closures below target

## Abandoned children

## Runner speed calibrations

#### speed-calibration-ubuntu-1: fails

- **Stratum and runner label**: ubuntu, on `ubuntu-latest`
- **Probe checksum**: `a072f0b89bc11f33`, the pinned checksum, on every
  probe line; the shipped workload is the all-core part only
- **Experiment slug**: `speed-calibration-ubuntu-1`, an A/A experiment of
  `test-integration` on `ubuntu-latest`, 10 repetitions per arm, pushed at
  20:54:53 on 2026-12-23 (UTC); every repetition succeeded
- **Base commit**: `1258340c` (the merge of PR #332), as both base and
  candidate
- **Run IDs per arm**:
  - baseline: 51436053438 (attempt 1, reps 1–10)
  - candidate: 51436053999 (attempt 1, reps 1–10)
- **Repetitions**: all 20 considered, from `mise run measure:calibrate-speed
  -- --experiment speed-calibration-ubuntu-1 --os ubuntu`; figures in
  seconds, the probe figure with its lowest and highest repeat, and the
  probe step's time:

  | run ID | rep | arm | all-core (lowest, highest) | probe step | release-guard | warm | group |
  | --- | --- | --- | --- | --- | --- | --- | --- |
  | 51436053438 | 1 | baseline | 0.7855 (0.784, 0.8834) | 9 | 900.11 | warm | group 1 |
  | 51436053999 | 1 | candidate | 0.9715 (0.9705, 0.9736) | 10 | 950.09 | warm | group 1 |
  | 51436053438 | 2 | baseline | 0.6097 (0.6037, 0.6263) | 8 | 801.39 | warm | group 1 |
  | 51436053999 | 2 | candidate | 0.5934 (0.5829, 0.5974) | 8 | 771.63 | warm | group 1 |
  | 51436053438 | 3 | baseline | 1.04 (1.0275, 1.0416) | 11 | 1127.6 | warm | group 2 |
  | 51436053999 | 3 | candidate | 1.0276 (1.027, 1.0358) | 11 | 1169.42 | warm | group 2 |
  | 51436053438 | 4 | baseline | 1.1958 (1.1621, 1.4526) | 12 | 1206.81 | warm | group 2 |
  | 51436053999 | 4 | candidate | 0.7872 (0.78, 0.7903) | 9 | 904.29 | warm | group 1 |
  | 51436053438 | 5 | baseline | 0.6876 (0.671, 0.6946) | 9 | 849.01 | warm | group 1 |
  | 51436053999 | 5 | candidate | 1.1366 (1.0225, 1.2319) | 11 | 1100.7 | warm | group 2 |
  | 51436053438 | 6 | baseline | 0.5664 (0.5642, 0.5766) | 8 | 734.93 | warm | group 1 |
  | 51436053999 | 6 | candidate | 1.1616 (1.1362, 1.4238) | 12 | 1159.11 | warm | group 2 |
  | 51436053438 | 7 | baseline | 1.4125 (1.4009, 1.4176) | 14 | 1121.77 | warm | group 2 |
  | 51436053999 | 7 | candidate | 1.0205 (1.0164, 1.0413) | 11 | 1109.41 | warm | group 2 |
  | 51436053438 | 8 | baseline | 0.7916 (0.7881, 0.9726) | 10 | 892.81 | warm | group 1 |
  | 51436053999 | 8 | candidate | 0.6003 (0.5874, 0.6261) | 7 | 772.6 | warm | group 1 |
  | 51436053438 | 9 | baseline | 1.1157 (1.113, 1.131) | 12 | 1112.46 | warm | group 2 |
  | 51436053999 | 9 | candidate | 0.7919 (0.7832, 0.8164) | 10 | 896.88 | warm | group 1 |
  | 51436053438 | 10 | baseline | 0.6281 (0.6247, 0.6447) | 7 | 790.94 | warm | group 1 |
  | 51436053999 | 10 | candidate | 0.6207 (0.6175, 0.634) | 11 | 768.28 | warm | group 1 |

- **Cold count**: 0; all 20 repetitions were warm
- **Guard band per part**: all-core 0.2905 (baseline rep 4: lowest 1.1621,
  highest 1.4526)
- **Result**: fails. The release-guard figures split into group 1 (12
  repetitions, 734.93 to 950.09) and group 2 (8 repetitions, 1100.7 to
  1206.81). Only the all-core part was tried. Its group order matches the
  release guard's, and its figures do not interleave: group 1 spans 0.5664
  to 0.9715 and group 2 spans 1.0205 to 1.4125. But the gap between them is
  0.049, 0.17 guard bands, short by 0.532 of twice the guard band (0.581)
- **Classifying part and why**: none
- **Status**: recorded only; `--write` writes nothing for fails

## Runner speed probe checks
