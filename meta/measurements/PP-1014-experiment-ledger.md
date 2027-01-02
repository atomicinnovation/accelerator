# PP-1014 experiment ledger

Every iteration of every PP-1014 improvement loop is recorded here: its
hypothesis, predicted saving and falsifier, the experiment's run IDs per
arm, the decision with its measured saving and, for a merged change, the
post-merge comparison. The ledger also records each gate change, each
ordinary removal or rename of a baseline test, each stage or loop closed
below target, each child abandoned by the user's decision, each runner
speed calibration, each classifying measure search and each runner speed
probe check. The comparisons, measured savings and
calibrations come from PP-1020's CI timing tool; this ledger only records
them.

A slug that names its measured lanes may have a failed repetition set
aside and given one re-run, at most 3 a slug: only a baseline failure
wholly outside the slug's measured lanes, in the job's task step, with a
failing test named for each failing task and each measured lane shown to
have passed. A slug is still ruled out by every candidate failure, every
timeout, set-up or probe failure, a failing measured lane, failing tasks
or tests that cannot be read, a re-run's own failure, and a failure that
would otherwise be set aside once 3 have been. A set-aside job's figures are used in no figure the harness
or `measure:compare-ci` reports. The README's **Failed repetitions**
(`tasks/README.md`) states the full rule, including what to do with a run
holding a set-aside job beside landed repetitions.

Append entries to the section for their kind, copying the kind's template
below and filling in every field. In a Gate change or an Ordinary removal
or rename entry, replace each list field's placeholder with nothing and its
example with your items, one sub-bullet each on a single line however long,
every test as its reference text and every check as its key text from
`PP-1014-baseline-inventory.json`; or replace both with `none` after the
colon. An Ordinary removal or rename entry names one ordinary commit, one
that is no CI change, by its full SHA in its Commit field and by its first
12 characters at the start of its heading, and lists the baseline
references that commit removed or renamed, each OS's reference on its own.
An Iteration entry may end
with notes after its fields, as its template shows: the evidence its
fields rest on, as a list. A Gate change entry amended after its pull
request merged, or recorded after its commit merged, carries one dated
note above its fields saying when, on whose decision and why. One
recorded after its commit merged is headed `<leaf> at <12-character
commit>: <commit subject>` and scopes its items everywhere. No other
entry carries text outside its fields.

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
- **Run IDs per arm**: <the runs with a landed repetition; for a slug
  with measured lanes, the runs that count and the runs holding a
  set-aside job beside landed repetitions, as ci-experiment:runs lists
  them>
  - baseline: <run IDs>
  - candidate: <run IDs>
- **Re-runs**: <for each repetition set aside and re-run: arm, failed
  repetition, failed run and job, each failing task with its failing test,
  the re-run's repetition and run, and the job IDs given to
  measure:compare-ci's --set-aside (none when its run was not given); or
  none>
- **Decision**: <accepted, rejected or pending, from the CI timing tool's
  comparison>
- **Speed classes**: <each speed class's runs per arm, judged or too thin,
  and the calibration's sha256; or pooled across speed classes, when the
  comparison was made with `--pooled-stratum`>
- **Measured saving**: <the saving the CI timing tool measured>
- **Pull request**: <the pull request that merged the change, or none>
- **Post-merge comparison**: <the CI timing tool's comparison after merge,
  with each side's runs per speed class, or not merged>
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

### Ordinary removal or rename

```markdown
#### <12-character commit>: <commit subject>

- **Commit**: <the commit's full 40-character SHA>
- **Baseline references removed**: <one item a line, `<reference>`, or
  none>
  - test:unit:tasks|ubuntu|tests/unit/tasks/test_example.py::test_one
- **Baseline references renamed**: <one item a line, `<reference>`, or
  none>
  - test:unit:tasks|ubuntu|tests/unit/tasks/test_example.py::test_two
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

### Classifying measure search

```markdown
#### <stratum> against <calibration experiment slug>: <qualified or no candidate qualifies>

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
  none, in a `fails` column>
- **Outcome**: <the chosen measure and why, or that none qualified and
  the criteria that ruled the candidates out>
- **Reproduction**: <the script's and expected output's location and
  revision, the command, how to refill the copies, and the date until
  which GitHub keeps the logs>
- **Follow-up**: <the work item that takes the search over, or none>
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
  probe step of at most 20 s; met or not, and which repetitions fell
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
- **Re-runs**: none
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
- **Re-runs**: none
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
- **Speed classes**: none; these runs predate PP-1063's per-class
  rule, and were compared pooled
- **Measured saving**: none (diagnostic)
- **Pull request**: none
- **Post-merge comparison**: not merged
- **Status**: complete; findings in
  `meta/work/PP-1043-run-the-release-guard-timing-experiment-e1.md`,
  Findings, "Thin LTO, before PR #335 (history)", "ubuntu"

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
- **Re-runs**: none
- **Decision**: diagnostic, not for merge; no perturbation verdict, as
  the arms held 1 and 2 landed repetitions of the 5 each needs when
  PR #335 superseded the slug. At the time `ci-experiment:push`
  counted the cancelled repetitions as landed, so it reported the
  targets met. The falsifier did not occur in the two candidate
  repetitions: no third-party unit compiled
- **Speed classes**: none; these runs predate PP-1063's per-class
  rule; baseline 1 and candidate 2 landed, too few to compare
- **Measured saving**: none (diagnostic)
- **Pull request**: none
- **Post-merge comparison**: not merged
- **Status**: complete, without a verdict: superseded by PR #335,
  which dropped thin LTO from the release profile these runs measured;
  its re-run is `e1-release-guard-macos-3`. Provisional findings in
  `meta/work/PP-1043-run-the-release-guard-timing-experiment-e1.md`,
  Findings, "Thin LTO, before PR #335 (history)"

#### e1-release-guard-ubuntu-2: where release-guard's time goes on ubuntu after PR #335 (PP-1043, E1)

- **Loop or stage**: Stage 1, tuning what exists; the release-guard lane
  of `test-integration` ([3], PP-1022)
- **Hypothesis**: the two release builds, now without LTO, still set
  `test:integration:release-guard`'s time, from a warm restore of the
  third-party crates
- **Predicted saving**: none (diagnostic). Pull-request runs since PR
  #335 show release-guard at about 273–362 s and `test-integration` at
  about 382–442 s on ubuntu
- **Falsifier**: more than half of either release build's elapsed time,
  split where the last unit other than the five seamed binaries
  finishes, going to third-party units, which a warm restore should have
  kept
- **Experiment slug**: `e1-release-guard-ubuntu-2`
- **Base commit**: `eb91890a` (the merge of PR #341); the candidate is
  `2546a4a6`, E1's diagnostics commit duplicated onto the base unchanged
- **Run IDs per arm** (all 4 CPUs, full match on `main`'s
  `v0-rust-c261ba7c…-test-integration-Linux-x64-b1c81373-6f165db2`):
  - baseline: 51798493221 (attempt 1, reps 1–10), 51849294360
    (attempt 3, reps 15–18), 51869748986 (attempt 4, reps 19–20),
    51872390660 (attempt 5, rep 21), 51951449280 (attempt 6, rep 22),
    51952797404 (attempt 7, rep 23); the repeat: 51958793032 (attempt
    8, reps 24–28), 51963239081 (attempt 9, reps 29–31)
  - candidate: 51798492921 (attempt 1, reps 1–10), 51849294380
    (attempt 3, reps 17–22), 51869748630 (attempt 4, rep 23); the
    repeat: 51958792800 (attempt 5, reps 24–28), 51963238524 (attempt
    6, rep 29)
  - refused by the in-run gate while `main`'s run 51802913712 had a
    macOS job queued, no repetition run: 51814576938 (baseline attempt
    2, reps 11–14) and 51814577268 (candidate attempt 2, reps 11–16)
- **Re-runs**: none
- **Decision**: diagnostic, not for merge. Perturbation verdict:
  rejected in the fast class, within noise in the slow class, on both
  the release-guard task figure and the job figure. The first
  comparison (10 fast runs per arm) named 16 task times more than 5%
  above the baseline's, release-guard's (236.5 → 266.8 s) among them;
  given the repeat (5 more fast repetitions per arm), the comparison
  over 15 per arm names 10 again: release-guard (245.0 → 268.6 s,
  +9.6%), `build:server:dev` (+9%), `build:cli:fixture-size` (+7%) and
  seven integration tasks (+6 to +22%); `build:cli:dev` drops out
  (+4.5%). By the rule the release-guard rise the repeat gives again
  is stated as a cost, at most about 24 s (10%) in the fast class and
  none in the slow class, so the candidate's per-unit times are upper
  bounds. The evidence points to runner speed instead:
  `build:server:dev` and `build:cli:fixture-size` finish before
  release-guard starts and are named again; the arms' single-core probe
  medians are equal (0.0694 and 0.0700 s), and per unit of single-core
  figure the job and release-guard do not rise (job 5187 → 5172,
  release-guard 3937 → 3848 s per probe-second, medians); the
  candidate's all-core probe median is 7% slower (0.733 → 0.785 s),
  and per unit of it the rises halve (release-guard +6%, job +5%). The
  job figure (326.0 → 347.0 s) is not named, as it stays below the
  baseline's maximum (374 s). No `crates:` rise: release-guard compiled
  no third-party crate in either arm. The falsifier did not occur: no
  third-party unit compiled in any invocation of the 23 candidate
  repetitions, and the two builds are 95% of the lane
- **Speed classes**: fast, baseline 15 and candidate 15 runs, judged
  (rejected, after the repeat); slow, baseline 11 and candidate 8 runs,
  judged (within noise); baseline rep 25 (run 51958793032) left out,
  its single-core figure 0.1101 s past the slow class's 0.1087 s, which
  `measure:compare-ci` reports as needing recalibration; calibration
  sha256
  `f2f1c4dbc6fc9a0201ec8f2712ea55085f2a7618e56e4d7e44e92e2c6d046ad2`
- **Measured saving**: none (diagnostic)
- **Pull request**: none
- **Post-merge comparison**: not merged
- **Status**: complete; findings in
  `meta/work/PP-1043-run-the-release-guard-timing-experiment-e1.md`,
  Findings, "ubuntu (`e1-release-guard-ubuntu-2`)"

#### e1-release-guard-ubuntu-without-lane: what release-guard costs the integration job on ubuntu (PP-1043, E1)

- **Loop or stage**: Stage 1, tuning what exists; the release-guard lane
  of `test-integration` ([3], PP-1022)
- **Hypothesis**: release-guard sets much of `test-integration`'s
  duration on ubuntu, so leaving it out shortens the job, and the
  runner time each pull request spends, by a measurable amount
- **Predicted saving**: less than the lane's own 245–342 s
  (`e1-release-guard-ubuntu-2`'s baseline medians), as
  `test:integration:skill-invocation` ends about 14 s after
  release-guard and the other tasks share the runner with it
- **Falsifier**: the job not shorter beyond noise in a judged class
- **Experiment slug**: `e1-release-guard-ubuntu-without-lane`
- **Base commit**: `eb91890a` (the merge of PR #341); the candidate is
  `35cba6fe`, the base with the body of the `release_guard` invoke task
  removed, so the lane runs nothing; `mise.toml` and the rust-cache key
  are the base's
- **Run IDs per arm** (all 4 CPUs, full match on `main`'s
  `v0-rust-c261ba7c…-test-integration-Linux-x64-b1c81373-6f165db2`):
  - baseline: 51953929800 (attempt 1, reps 1–5), 51956412530
    (attempt 2, reps 6–7), 51964984038 (attempt 3, reps 8–12),
    51968102467 (attempt 4, reps 13–16)
  - candidate: 51953929812 (attempt 1, reps 1–5), 51956413199
    (attempt 2, reps 6–7), 51964984190 (attempt 3, reps 8–12),
    51968102841 (attempt 4, reps 13–16), 51984519499 (attempt 5,
    reps 17–21)
- **Re-runs**: none
- **Decision**: diagnostic, not for merge. On the job figure
  `job:e1-release-guard-ubuntu-without-lane / ubuntu-latest` both
  classes are accepted with no regression. The overall verdict prints
  "rejected" only through the test-count guard, release-guard's 16
  tests against none, which is the change under test
- **Speed classes**: fast, baseline 11 and candidate 14 runs, judged
  (accepted); slow, baseline 5 and candidate 7 runs, judged (accepted);
  calibration sha256
  `f2f1c4dbc6fc9a0201ec8f2712ea55085f2a7618e56e4d7e44e92e2c6d046ad2`
- **Measured saving**: the job's median falls from 342.0 s to 239.0 s
  in the fast class (−103 s, −30%) and from 427.0 s to 297.0 s in the
  slow class (−130 s, −30%), measured on a diagnostic candidate that
  is not for merge
- **Pull request**: none
- **Post-merge comparison**: not merged
- **Status**: complete; findings in
  `meta/work/PP-1043-run-the-release-guard-timing-experiment-e1.md`,
  Findings, "ubuntu without the lane"

Notes:

- Every other integration task ran a quarter to a half faster without
  the lane (fast-class medians: `build:cli:dev` 102.6 → 51.1 s,
  `test:integration:skill-invocation` 172.6 → 116.2 s,
  `test:integration:tasks` 230.7 → 168.1 s; slow-class medians:
  `build:cli:dev` 125.6 → 77.3 s, `test:integration:tasks` 277.1 →
  187.0 s), the contention the lane's release builds cause on the
  4-CPU runner.
- The first 5 fast runs per arm gave 342.0 → 225.0 s (−117 s); the
  top-ups to 11 and 14 settled it at −103 s.

#### e1-release-guard-macos-3: where release-guard's time goes on 3-CPU macOS after PR #335 (PP-1043, E1)

- **Loop or stage**: Stage 1, tuning what exists; the release-guard lane
  of `test-integration` ([3], PP-1022)
- **Hypothesis**: the two release builds, now without LTO, still set
  `test:integration:release-guard`'s time, from a warm restore of the
  third-party crates
- **Predicted saving**: none (diagnostic)
- **Falsifier**: more than half of either release build's elapsed time,
  split where the last unit other than the five seamed binaries
  finishes, going to third-party units, which a warm restore should have
  kept
- **Experiment slug**: `e1-release-guard-macos-3`
- **Base commit**: `728947bf` (the merge of PR #343); the candidate is
  `374235c1`, E1's diagnostics commit (`--timings --verbose` on
  release-guard's own cargo builds under `_RELEASE_GUARD_TARGET_DIR`,
  `-s` on its pytest call) on the base
- **Run IDs per arm** (3 CPUs, full match on `main`'s
  `…-test-integration-Darwin-arm64-e4753c4d-6f165db2`):
  - baseline: 51865709125 (attempt 1, rep 1), 51867993845 (attempt 2,
    rep 2)
  - candidate: 51865709809 (attempt 1, rep 1); 51867993066 (attempt 2,
    rep 2) failed
- **Re-runs**: none
- **Decision**: diagnostic, not for merge; no perturbation verdict, as
  the slug was ruled out when candidate rep 2 failed
  `test:integration:design-automation`'s "navigate then snapshot
  returns the page as an ARIA snapshot" with `socket hang up`
  (`ECONNRESET`), a test in `test-run.js:158` the candidate does not
  touch; the baseline later failed the same way, against the same
  daemon, in another test file, `daemon-runtime.test.js:601`
  (`e1-release-guard-macos-5`)
- **Speed classes**: macOS 3-CPU is uncalibrated; one class of
  unmeasured speed, baseline 2 and candidate 1 landed, too thin
- **Measured saving**: none (diagnostic)
- **Pull request**: none
- **Post-merge comparison**: not merged
- **Status**: complete, without a verdict: ruled out by a flake
  outside the candidate's code; re-run as `e1-release-guard-macos-4`

#### e1-release-guard-macos-4: the same, re-run (PP-1043, E1)

- **Loop or stage**: Stage 1, tuning what exists; the release-guard lane
  of `test-integration` ([3], PP-1022)
- **Hypothesis**: the two release builds, now without LTO, still set
  `test:integration:release-guard`'s time, from a warm restore of the
  third-party crates
- **Predicted saving**: none (diagnostic)
- **Falsifier**: more than half of either release build's elapsed time,
  split where the last unit other than the five seamed binaries
  finishes, going to third-party units, which a warm restore should have
  kept
- **Experiment slug**: `e1-release-guard-macos-4`
- **Base commit**: `728947bf`; the candidate is `374235c1`
- **Run IDs per arm**:
  - baseline: 51871102766 (attempt 1, rep 1), landed
  - candidate: 51871102351 (attempt 1, rep 1) failed
- **Re-runs**: none
- **Decision**: diagnostic, not for merge; no perturbation verdict, as
  the slug was ruled out when candidate rep 1 failed
  `build:server:dev` with "failed to run custom build command for
  `accelerator-visualiser` … build-script-build: cannot execute binary
  file" under `cli/target/debug`. The candidate builds only under
  release-guard's own target directory, so it cannot share
  `cli/target/debug`; most likely a race between concurrent dev builds
  on macOS, as in PP-1047
- **Speed classes**: uncalibrated; baseline 1 landed, candidate 0
- **Measured saving**: none (diagnostic)
- **Pull request**: none
- **Post-merge comparison**: not merged
- **Status**: complete, without a verdict: ruled out by the dev
  build-script race; re-run as `e1-release-guard-macos-5`

#### e1-release-guard-macos-5: the same, re-run again (PP-1043, E1)

- **Loop or stage**: Stage 1, tuning what exists; the release-guard lane
  of `test-integration` ([3], PP-1022)
- **Hypothesis**: the two release builds, now without LTO, still set
  `test:integration:release-guard`'s time, from a warm restore of the
  third-party crates
- **Predicted saving**: none (diagnostic)
- **Falsifier**: more than half of either release build's elapsed time,
  split where the last unit other than the five seamed binaries
  finishes, going to third-party units, which a warm restore should have
  kept
- **Experiment slug**: `e1-release-guard-macos-5`
- **Base commit**: `728947bf`; the candidate is `374235c1`; pushed at
  12:23 UTC on 2026-12-26 with `--repetitions 10`, after a first push
  at 12:14 could not reach `origin` (exit 75)
- **Run IDs per arm**:
  - baseline: 51947104194 (attempt 1, rep 1) failed
  - candidate: 51947104080 (attempt 1, rep 1), landed
- **Re-runs**: none
- **Decision**: diagnostic, not for merge; no perturbation verdict, as
  the baseline's rep 1 failed
  `test:integration:design-automation`'s "a header declared without a
  location warns and strips" (`daemon-runtime.test.js:601`) with
  `socket hang up` (`ECONNRESET`), against the same daemon as
  `e1-release-guard-macos-3`'s candidate failure in `test-run.js:158`,
  so that flake is the base's own. The harness
  refuses every later push of the slug, and the experiment stopped
  there, as instructed, with no further restart. `measure:compare-ci
  --os macos --cpus 3` gave "too few runs (uncalibrated)" on both the
  release-guard task and the job figure. The falsifier did not occur in
  either landed candidate repetition (this slug's and
  `e1-release-guard-macos-3`'s): no third-party unit compiled
- **Speed classes**: uncalibrated; baseline 0 and candidate 1 landed
- **Measured saving**: none (diagnostic)
- **Pull request**: none
- **Post-merge comparison**: not merged
- **Status**: complete, without a verdict: across the three slugs, 3
  baseline and 2 candidate repetitions landed, against 5 per arm;
  findings in
  `meta/work/PP-1043-run-the-release-guard-timing-experiment-e1.md`,
  Findings, "macOS, 3-CPU, ruled out"

Notes:

- Follow-up: the design-automation daemon runtime test's `socket hang
  up` on macOS (two subtests, one in each arm), and the macOS dev
  build's "cannot execute binary file" build-script race, each failed a
  repetition outside the code under test.

#### e1-release-guard-macos-6: the same, after PRs #344 and #345 (PP-1043, E1)

- **Loop or stage**: Stage 1, tuning what exists; the release-guard lane
  of `test-integration` ([3], PP-1022)
- **Hypothesis**: the two release builds, now without LTO, still set
  `test:integration:release-guard`'s time, from a warm restore of the
  third-party crates
- **Predicted saving**: none (diagnostic). The provisional figures of
  `e1-release-guard-macos-3` to `-5`: release-guard median 616.9 s over
  3 baseline repetitions, about 87% of a 706 s `test-integration` job
- **Falsifier**: more than half of either release build's elapsed time,
  split where the last unit other than the five seamed binaries
  finishes, going to third-party units, which a warm restore should have
  kept
- **Experiment slug**: `e1-release-guard-macos-6`
- **Base commit**: `5f328b7c` (the merge of PR #345, after PR #344);
  the candidate is `45edb72c`, E1's diagnostics commit `374235c1`
  duplicated onto the base unchanged; pushed with `--job
  test-integration --os macos-latest --timeout-minutes 60
  --repetitions 10`, paired single-repetition attempts, from 00:09 UTC
  on 2026-12-27, after the day's 24-run limit held it back from 21:32
- **Run IDs per arm** (3 CPUs, full match on `main`'s
  `…-test-integration-Darwin-arm64-e4753c4d-6f165db2`):
  - baseline: 52029466788 (rep 1), 52032947494 (rep 3), 52034956496
    (rep 4), 52036464617 (rep 5), 52038980003 (rep 6), 52041477598
    (rep 7), 52045077862 (rep 9), 52047322399 (rep 10); 52048879165
    (rep 11) failed
  - candidate: 52029466891 (rep 1), 52031118281 (rep 2), 52032946807
    (rep 3), 52034956585 (rep 4), 52036466584 (rep 5), 52038980149
    (rep 6), 52045077787 (rep 9), 52047322089 (rep 10)
  - not landed: cancelled by GitHub after 15 minutes with no hosted
    macOS runner acquired, 52031118137 and 52043298172 (baseline 2 and
    8), 52041477180, 52043297136 and 52048879299 (candidate 7, 8 and
    11, the last cancelled while baseline 11 failed)
- **Re-runs**: none
- **Decision**: diagnostic, not for merge. The slug was ruled out when
  baseline rep 11 failed `test:integration:design-automation`: "links
  names the current page and resolves same-origin paths"
  (`daemon-runtime.test.js:149`) and "navigate then snapshot returns
  the page as an ARIA snapshot" (`test-run.js:158`) each timed out at
  30 s, the base's own code, against the same daemon and in the same
  two test files as `e1-release-guard-macos-3`'s (`test-run.js`) and
  `-5`'s (`daemon-runtime.test.js`) `socket hang up`, now as a timeout
  after PR #345, so PP-1074's fix did not fully fix the daemon flake;
  the experiment stopped there. The 8 landed
  repetitions per arm before it meet the 5 the rule needs.
  `measure:compare-ci --os macos --cpus 3` over them gives rejected on
  both the release-guard task figure and the job figure, through 10
  task times more than 5% above the baseline's: `build:cli:dev`
  (179.4 → 202.2 s), `build:cli:fixture-size` (+8%) and eight
  integration tasks (+8 to +29%), none of which the candidate changes;
  all of them run beside release-guard's builds, whose only change is
  `--timings --verbose`. Release-guard itself is not
  named (594.9 → 604.5 s, +1.6%), nor is the job (690.5 → 704.0 s,
  +2.0%). The evidence points to runner speed: the candidate's
  single-core probe median is 20% slower (0.1215 → 0.1452 s), and per
  unit of it release-guard and the job fall (4572 → 4439 and 5266 →
  5116 s per probe-second, medians). No `crates:` rise: no third-party
  crate compiled in either arm. The falsifier did not occur: no
  third-party unit compiled in any invocation of the 8 candidate
  repetitions
- **Speed classes**: macOS 3-CPU is uncalibrated; one class of
  unmeasured speed, baseline 8 and candidate 8 runs, judged (rejected)
- **Measured saving**: none (diagnostic)
- **Pull request**: none
- **Post-merge comparison**: not merged
- **Status**: complete; the slug closed by a flake outside the
  candidate's code after the 8 landed repetitions per arm the verdict
  rests on; the macOS figures confirm the provisional ones; findings
  in
  `meta/work/PP-1043-run-the-release-guard-timing-experiment-e1.md`,
  Findings, "macOS, 3-CPU (`e1-release-guard-macos-6`)"

Notes:

- Release-guard on macOS, 3 CPUs, over the 8 baseline repetitions:
  median 594.9 s (397.2–671.5 s), in a `test-integration` job of median
  690.5 s (472–788 s); per repetition, release-guard is 83–89% of the
  job, median 85.1% (86.2% as a ratio of the medians). Over all 16
  landed repetitions: 602.3 s, 690.5 s and a median share of 86.0%.
  Against the provisional 616.9 s of a 706 s job (87%), the lane is
  about 22 s and 2 points lower, within the runner spread.
- The two release builds are 97% of the lane (96–98%) in the 8
  candidate repetitions: `build-default` median 561.6 s (489.0–697.2),
  `build-test-loopback` 28.5 s (22.0–34.7), `check-guarded` 8.7 s
  (6.8–11.0), pytest's start-up about 7–14 s and the checks after the
  last build 0.3–4.3 s. `build-default` 486 fresh and 32 dirty units,
  `build-test-loopback` 8 dirty, `check-guarded` 32 dirty, in every
  repetition.
- The binary phase stays small: split where the last unit other than
  the five binaries finishes, 11.4–26.1 s of `build-default` (median
  13.1 s, 2–4%) and 1.4–2.9 s of `build-test-loopback`. The rest is
  workspace crates: `research-adapters` (287–392 s) and
  `work-adapters` (286–369 s) end the longest chains, with the
  `accelerator` library (247–314 s) and `vcs-adapters` (134–231 s).
- Release-guard ends the job: it finishes 54–84 s (median 69 s) after
  the last other integration task (`test:integration:tasks`,
  `conformance` or `research`), and the job runs a median 92 s past
  the lane's own time.
- Follow-up: PP-1073's fix for the dev build-script race held, but
  PP-1074's did not fully fix the design-automation daemon flake: on
  macOS its tests still fail, now as 30 s timeouts in
  `daemon-runtime.test.js:149` and `test-run.js:158` rather than
  `socket hang up`; followed up in `draft-adaz61` (promoted to PP-1080 on
  2026-12-27).

#### release-guard-canary-ubuntu: replace release-guard's builds with a test-loopback canary

- **Loop or stage**: Stage 1, tuning what exists; the release-guard lane
  of `test-integration` ([3], PP-1022)
- **Hypothesis**: release-guard's two release builds spend about 95% of
  the lane recompiling the workspace crates the five seamed binaries
  depend on; building a test-loopback canary that depends only on a
  shared seam crate instead proves the same scan properties without that
  recompile, so `test-integration` takes less runner time on each
  pull-request run
- **Predicted saving**: `job:release-guard-canary-ubuntu /
  ubuntu-latest`, ubuntu, per run: fast class 61.6 s to 95.6 s, slow
  class 85.6 s to 119.6 s, with C, the canary's two builds and its
  fidelity check, taken as 3.6 s, measured locally in Phase 5 of the
  PP-1022 plan. Derivation in the design note below
- **Falsifier**: the measured saving, in this experiment or in the
  pull-request comparison, below the lower bound in any judged class.
  Merge-to-prerelease: the four canary cross-compiles and scans and the
  launcher checks taking more than 22 s in any of the first three
  post-merge prereleases (see the design note)
- **Experiment slug**: `release-guard-canary-ubuntu`
- **Base commit**: `35e6e833` (the merge of PR #349); the candidate is
  `8f439ddf`, the gate change `3718555e` with `tasks/ci_experiment/`
  restored to the base's, since the harness refuses an attempt whose
  harness files differ from the base's (see the notes)
- **Run IDs per arm** (all 4 CPUs, runner image `ubuntu-26.04` version
  `20261214.36.1` in every repetition; the baseline restored `main`'s
  `v0-rust-c261ba7c…-test-integration-Linux-x64-b1c81373-a5b9007e`
  with a full match, the candidate restored the same entry by prefix
  for its key `…-b1c81373-37727a99`; neither saved):
  - baseline: 52076122717 (attempt 1, reps 1–5), 52095500111
    (attempt 2, reps 6–7), 52096493048 (attempt 3, reps 8–9),
    52097539613 (attempt 4, rep 10)
  - candidate: 52076122043 (attempt 1, reps 1–5), 52095500948
    (attempt 2, rep 6)
- **Re-runs**: none
- **Decision**: accepted in the fast class, the one class judged: on
  `job:release-guard-canary-ubuntu / ubuntu-latest` every candidate
  run (236–257 s) lies below the baseline's minimum (299 s), with no
  regression and no failing task. `measure:compare-ci`'s overall
  verdict prints "rejected" only through the test-count guard,
  release-guard's 16 tests against 13, which the Gate change entry
  `test:integration:release-guard` accounts for (see the notes)
- **Speed classes**: fast, baseline 5 and candidate 5 runs, judged
  (accepted); slow, baseline 5 and candidate 0 runs, too thin; one
  candidate repetition (single-core 0.0858 s) unclassified, between the
  classes; calibration sha256
  `f2f1c4dbc6fc9a0201ec8f2712ea55085f2a7618e56e4d7e44e92e2c6d046ad2`
- **Measured saving**: 79 s per run in the fast class, the job's median
  falling from 324.0 s to 245.0 s (−24%), inside the predicted 61.6 s to
  95.6 s and above its lower bound, so the falsifier does not fire; the
  slow class is not judged, so its 85.6 s to 119.6 s is untested. It
  stays untested rather than topped up by a further slug: the harness's
  target, 5 landed per arm in one speed class of each stratum, is met,
  a top-up cannot choose a class, and the falsifier counts judged
  classes only
- **Pull request**: #358, approved by the user for merge on 2026-12-28
  (recorded in the design note) and merged at 12:28:43 UTC that day as
  `d66ee540`
- **Post-merge comparison**: the pull-request comparison is recorded
  (2026-12-29, notes below). The fast class is judged: 340 s to 260 s,
  an 80 s saving inside the predicted 61.6 s to 95.6 s, so the
  falsifier does not fire. The slow class is too thin, with 5 runs
  before and 2 after. It has one shortfall, PR #358's own cost in
  `test:unit:tasks`: the slower existing rust-cache rule tests, about
  +45 s, and its 284 added tests, about +21 s. The user declined its
  revert on 2026-12-29. The merge-to-prerelease
  comparison is recorded (2026-12-30, notes below) and has a shortfall
  too: against the 6 like-for-like runs before the merge, median working
  time rose from 3383 s to 3538.5 s, 155.5 s, over the 42 s limit. How
  much of it is unexplained is not quantified. The user declined its
  revert on 2026-12-30. The 22 s falsifier over the first three
  prereleases does not fire
- **Status**: complete, with two shortfalls whose reverts the user
  declined. The user's decisions of 2026-12-26, the user's
  final approval of 2026-12-27, the user's approval of PR #358 for merge
  of 2026-12-28 and the user's decisions of 2026-12-29 and 2026-12-30
  on the post-merge comparisons are recorded in the design note below.
  The experiment's verdict is recorded; the pull request is Phase 7 of the
  PP-1022 plan

Notes, the design note for PP-1022, drafted on 2026-12-26 (UTC):

- Standing of this note: drafted as the agent's recommendations; the
  user's decisions of 2026-12-26 are recorded in the "Decisions" item
  below, and the items they change are amended in place to match. The ubuntu figures come from E1's complete re-run
  after PR #335. The macOS figures come from E1's confirmation re-run
  `e1-release-guard-macos-6` (8 landed repetitions per arm), which
  replaced, in place, the provisional figures of
  `e1-release-guard-macos-3` to `-5` (3 baseline, 2 candidate runs).
  E1's iterations are recorded on PP-1043's change, not yet on `main`;
  they are cited here by slug and run ID.
- The macOS confirmation re-run, `e1-release-guard-macos-6`: base
  `5f328b7c` (the merge of PR #345), candidate `45edb72c` (E1's
  diagnostics commit duplicated onto the base unchanged), 3 CPUs and a
  full cache match in every landed repetition. Baseline runs
  52029466788, 52032947494, 52034956496, 52036464617, 52038980003,
  52041477598, 52045077862 and 52047322399; candidate runs 52029466891,
  52031118281, 52032946807, 52034956585, 52036466584, 52038980149,
  52045077787 and 52047322089. Baseline repetition 11 (52048879165)
  failed on the design-automation daemon flake (see "Risks for the
  experiment" below), which closed the slug after the 8 landed per arm.
  `measure:compare-ci` judged it rejected on runner speed: ten other
  tasks ran 5–29% slower in the candidate arm and its single-core probe
  was 20% slower, while release-guard (+1.6%) and the job (+2.0%) were
  not named. Its candidate is a diagnostics candidate, not a
  without-lane arm: no macOS without-lane arm has ever run, so the macOS
  job saving without the lane is derived below, not measured.
- Chosen design, ubuntu (decided by the user on 2026-12-26, decision 1
  below): (b). The release-guard lane keeps its name, task, job,
  target dir and cache entry, builds a test-loopback canary twice
  (with and without `test-loopback`) in place of the five seamed
  binaries, runs a fidelity check of the canary against the release
  builds, and keeps the five-crate release `cargo check` as before; the
  build-stamp half of property 4 moves to the release path, and the
  release path gains the cross-compiled canary scan (decisions 4 to 6).
  Reason: the
  lane's time goes to recompiling workspace crates a canary depending
  only on the seam crate never compiles, and staying inside
  `test-integration` needs no harness, job, cache key, ruleset or
  `default` change.
- Chosen design, macOS (decided by the user on 2026-12-26, decisions 1
  and 2 below; figures from `e1-release-guard-macos-6`): (b), the same
  canary lane. Reason: on macOS
  the builds are an even larger share of the lane (97%, 96–98%), and the
  canary costs seconds while covering a native Mach-O link and `-C
  strip` on the host toolchain.
- Delivery (decided by the user on 2026-12-26, decision 9 below): both
  OSes in one pull request, so no ubuntu-first sibling. Reason: the change
  is one lane run by the same job on both OSes, and the macOS figures
  favour (b) at least as strongly as ubuntu's.
- ubuntu, where the time goes (`e1-release-guard-ubuntu-2`, base
  `eb91890a`, candidate `2546a4a6`, diagnostics from the first 17
  candidate repetitions of runs 51798492921, 51849294380 and
  51869748630): the lane takes 285.3 s at the median; `build-default`
  219.7 s, `build-test-loopback` 43.4 s, the release `cargo check` 10.7
  s, pytest's start-up 4.8 s, the scan and stamp checks 0.6 s. The two
  builds are 95% of the lane (93–97%). Third-party crates restore warm:
  none compiled in any invocation of any of the 23 candidate
  repetitions. The binaries' own phase is 14.5 s of `build-default`
  (4–8%); the rest, 203.3 s, compiles the 25 workspace library crates
  the five binaries reach.
- ubuntu, runner cost (`e1-release-guard-ubuntu-without-lane`, base
  `eb91890a`, candidate `35cba6fe`; baseline runs 51953929800,
  51956412530, 51964984038, 51968102467; candidate runs 51953929812,
  51956413199, 51964984190, 51968102841, 51984519499): accepted in both
  speed classes. Without the lane `test-integration`'s median falls from
  342.0 to 239.0 s in the fast class (−103 s, −30%) and from 427.0 to
  297.0 s in the slow class (−130 s, −30%), against the lane's own
  270.5 and 348.0 s, because the other integration tasks share the
  runner with it (fast-class `build:cli:dev` 102.6 → 51.1 s,
  `test:integration:tasks` 230.7 → 168.1 s).
- ubuntu, effect on the integration job (`e1-release-guard-ubuntu-2`):
  the lane does not end the job; `test:integration:skill-invocation`
  ends a median 13.5 s after it. The job, 303–444 s, sits far below the
  pull request's critical path (macOS unit tests, about 1303–1342 s),
  so an ubuntu saving frees runner time but shortens no pull request.
- macOS, where the time goes (`e1-release-guard-macos-6`, diagnostics
  from its 8 candidate repetitions): `build-default` median 561.6 s
  (489.0–697.2 s), `build-test-loopback` 28.5 s (22.0–34.7 s), the
  release `cargo check` 8.7 s (6.8–11.0 s), pytest's start-up about
  7–14 s, the checks after the last build 0.3–4.3 s. The builds are 97%
  of the lane (96–98%). No third-party crate compiled in any invocation.
  The binaries' phase is a median 13.1 s of `build-default` (11.4–26.1
  s, 2–4%); the rest compiles workspace crates, with `research-adapters`
  and `work-adapters` ending the longest chains.
- macOS, runner cost (`e1-release-guard-macos-6`, its 8 baseline
  repetitions): the lane takes a median 594.9 s (397.2–671.5 s) of a
  690.5 s job (472–788 s), 85.1% per run at the median (86.2% as a ratio
  of the medians). The fresh baseline below agrees: 648.5 s of a 781 s
  job, 83%. No macOS without-lane arm has run, so the share of the lane
  the job would not otherwise spend is not measured on macOS; the
  prediction below derives it, marked derived.
- macOS, effect on the integration job (`e1-release-guard-macos-6`): the
  lane ends the job; it finishes a median 69 s (54–84 s) after the last
  other integration task (`test:integration:tasks`, `conformance` or
  `research`), and the job runs a median 92 s past the lane's own time.
  The job, 472–788 s, sits below the critical path of about 1303–1342 s,
  so the saving frees macOS runner time without shortening a pull
  request.
- Property 1, scan sees the marker, under (b): the canary built with
  `test-loopback`, release profile, debug assertions on, fails
  `_assert_no_test_loopback`, with a byte-patched copy lacking the
  marker shown not rejected; release-guard lane, `test-integration`, both
  OSes, on pull requests and on `main`, where `prerelease` needs it. On
  the `zigbuild` link path (decision 5): `cli_cross_compile` builds the
  canary with `test-loopback` for each of the four release triples,
  through the same `cargo zigbuild --release --target <triple>` as the
  shipped artefacts with only debug assertions turned on, in a target dir
  of its own, and refuses to continue unless the scan's marker test,
  shared with `_assert_no_test_loopback`, sees the canary's marker;
  `prerelease:prepare` and `release:prepare`.
- Property 2, clean build passes the scan, under (b): the canary built
  without `test-loopback` passes the scan, with a copy carrying the
  marker shown rejected; the same lane. The prerelease scan over every
  shipped artefact stays.
- Property 3, the seam cannot ship, under (b): the existing `cargo check
  --release --keep-going` over the five seamed binaries, left exactly as
  before, plus the same check on the canary; the same lane.
- Property 4, commit half, under (b) and (f):
  `assert_staged_launchers_built_from` in `prerelease:prepare` and
  `release:prepare`, unchanged; its failing-fixture test is
  `tests/unit/tasks/test_build.py::TestAssertStagedLaunchersBuiltFrom::test_raises_when_a_launcher_lacks_the_head_commit`.
- Property 4, build-stamp half, under (b) and under (f) alike (decisions
  4 and 6): two release-path checks, run by `prerelease:prepare` and
  `release:prepare` right after `assert_staged_launchers_built_from`.
  `assert_staged_launchers_carry_build_stamp` greps each of the four
  staged launchers' bytes for an RFC 3339 build timestamp no earlier than
  HEAD's commit time and no later than the check, each bound widened by
  a five-minute clock-skew allowance, so all four are observed and none
  is inferred; the launcher
  passes its build timestamp through `std::hint::black_box`, as it does
  its commit, so the optimiser cannot leave it out of a stripped binary
  as one run of bytes. `assert_host_launcher_carries_build_stamp` runs the
  host launcher (`darwin-arm64` on today's macOS release runners) and
  refuses one whose `version` report lacks a timestamp inside the same
  window, so the report a
  user sees is observed too. The checks leave pull requests: today's pull-request check sees
  only `VERGEN_IDEMPOTENT_OUTPUT`, while the release-path check sees the
  real timestamp of a shipped launcher before it is published; that
  move is part of the gate change the user approves. Recommended over
  keeping a release launcher build, which would bring back most of the
  workspace compile (b) removes.
- Native host builds on pull requests, `zigbuild` on the release path:
  on pull requests properties 1 and 2 are proven on
  `x86_64-unknown-linux-gnu` with the system linker on ubuntu and
  `aarch64-apple-darwin` with Apple's linker on macOS. The shipped
  artefacts are linked by `cargo zigbuild` for two musl and two darwin
  triples, a path no pull-request check covers, today or after the
  change. There property 1 is proven by the cross-compiled canary scan
  (decision 5) and property 2 by the prerelease scan over every shipped
  artefact, both before anything is signed or published.
- The fidelity check's reach: it resolves the canary's effective release
  profile and the seamed binaries' as the `prerelease` and `release`
  jobs of `main.yml` build them, refuses any difference in opt-level,
  LTO, strip or codegen units, holds debug assertions on as the guard
  reference, reads the marker mechanism from the seam crate, and refuses
  any profile or rustflags source it does not model. Its coupling to the
  layout of `main.yml` is a conscious choice. It models committed
  sources and the lane runner's cargo config, not env exported by a
  `uses:` action nor the release runner's machine-level cargo config.
- Predicted saving, definition: `saving = (baseline job median −
  without-lane job median) − canary lane residual`, per run, within a
  speed class. The residual is bounded from above by the lane's
  non-build share in E1's diagnostics (the release check, pytest's
  start-up and the scan) plus the canary's two builds and the fidelity
  check, measured locally in Phase 5 with the canary and seam cleaned
  from the target dir, as CI compiles them cold, and doubled. The
  subtraction treats the residual as adding to the job, a conservative
  bound since the lanes run concurrently. Phase 3 finalises the range
  with the measured canary time and the fresh baseline.
- Predicted saving, ubuntu (provisional, canary residual pending):
  about 70–125 s per run. Lower: the fast class's −103 s less twice the
  non-build share's 16.1 s; upper: the slow class's −130 s less the
  smallest release check observed, 5.4 s.
- Predicted saving, macOS, the job saving without the lane, J (derived
  from `e1-release-guard-macos-6`, not measured, since no macOS
  without-lane arm has run): about 54 s to about 269 s per run. Lower:
  without the lane the job would end when the last other integration
  task ends, so J is at least the lane's lead over that task, 69 s at
  the median and 54 s at the smallest; this part is measured, and holds
  even if no other task runs faster without the lane. Upper: for the
  526 s (594.9 − 69 s) the lane overlaps the other tasks its builds
  compete with them for the 3 CPUs; ubuntu's measured relief, job saving
  per second of a lane that ends no job (0.374–0.381), applied to those
  526 s gives 197–200 s, so J is at most about 266–269 s. The upper part
  is extrapolated from 4-CPU ubuntu to 3-CPU macOS: fewer CPUs could make
  the relief larger, other tasks waiting less on CPU could make it
  smaller, and nothing on macOS measures it, so its uncertainty is of
  the order of the relief itself. The provisional upper, 231–235 s,
  scaled the whole lane by ubuntu's ratio, counting the lead as
  overlapped; the same method on the re-run's 594.9 s gives
  222.5–226.7 s.
- Merge-to-prerelease change: about 8–40 s added to
  `prerelease:prepare` (and `release:prepare`), derived, measured locally
  in Phase 5: 0–15 s from compiling the seam crate and canary in each of
  the four shipped cross-compiles and running the host launcher's
  `version` once; 8–20 s from the cross-compiled canary scan, four
  `cargo zigbuild` builds of a two-crate graph in a target dir of their
  own at about 2–5 s each (std comes prebuilt with each rustup target and
  zig's libc cache is warm from the shipped cross-compile of the same
  triple), plus four scans of a binary of a few hundred kilobytes; under
  2 s from grepping the four staged launchers, a few tens of megabytes
  in all, for the timestamp; nothing at run time from `black_box`. The
  parts sum to 8–37 s, the upper bound rounded up. Against PP-1046's
  `prerelease:prepare` median of 72.0 minutes (runs 51498542558/4 and
  51522550007/2), under 1%, far inside that step's run-to-run spread, so
  the falsifier is the duration of the work that runs on its own (the
  four canary cross-compiles and scans and the launcher checks) in each
  of the first three post-merge prereleases exceeding 22 s, read from
  the canary builds' cargo `Finished` lines and the log timestamps of
  the new checks' success lines; the 0–15 s inside the shipped
  cross-compiles is measured once with `--timings` before merge. The change alters the release path, so the
  merge-to-prerelease comparison over 8 `main` runs each side is still
  recorded after merge, as a coarse check.
- macOS runner-seconds added on `main` or nightly: none beyond the
  canary compiles, scan and launcher checks inside `prerelease`, counted
  above. Nothing moves to
  `main` or a nightly schedule, so no per-day comparison applies.
- Calibration: the lane keeps its name, so `SPEED_GROUPING_TASK`
  (`test:integration:release-guard`) still finds its figure and the
  committed ubuntu classes keep working; placement reads only the
  probe. The calibration's classifying part, from
  `tasks/shared/ci_timing/runner_speed_calibration.toml`, is
  `single-core` (stratum `ubuntu`, experiment
  `speed-calibration-ubuntu-2`, sha256 `f2f1c4db…`).
  `speed-calibration-ubuntu-2` still classifies post-#335 runs: it
  judged `e1-release-guard-ubuntu-without-lane` and
  `e1-release-guard-ubuntu-2` in both classes. A future calibration
  would group on a figure that no longer measures a compile, so a
  sibling item, `draft-pve89h` (promoted to PP-1100 on 2026-12-29), moves the
  grouping figure, and no new calibration is attempted until it lands
  (accepted by the user on 2026-12-26, decision 7 below).
  On 2026-12-30 PP-1100 recorded that no figure in the job qualifies, and
  the user decided to keep the committed classes and the grouping task.
  PP-1076 takes over the search, and no new calibration is attempted until
  it lands. See the entry `ubuntu grouping tasks against
  speed-calibration-ubuntu-2` under "Classifying measure searches".
- Checks left exactly as before: the five-crate release check (task
  `test:integration:release-guard`, fixture `guarded_release_check` and
  test `test_a_release_build_with_test_loopback_does_not_compile` for
  each of the five, env `CARGO_PROFILE_RELEASE_DEBUG_ASSERTIONS=false`
  and `VERGEN_IDEMPOTENT=1`, target dir `cli/target/release-guard`);
  the prerelease scan, `_assert_no_test_loopback` inside
  `cli_cross_compile`, over every `_CLI_RELEASE_BINARIES` entry on all
  four triples; and `assert_staged_launchers_built_from`.
- Rejected, (d) a job of its own: it would run the whole lane beside
  nothing, repeating set-up, so its runner cost exceeds today's on both
  OSes; it needs a harness change and an extra concurrent macOS job.
- Rejected, (b) plus (d): the canary's checks take seconds, so a job of
  their own would spend more on set-up than it frees, with the same
  harness change and extra macOS job.
- Rejected, (e) the full lane on `main` and nightly: a move, not a cut,
  of macOS runner-seconds, and `main` is a path to a release whose
  prerelease would wait on it.
- Rejected, (f) removal: property 1 would have no check on a real
  release binary; the unit test scans synthetic bytes only.
- Rejected, no change, on both OSes: the without-lane arm bounds
  ubuntu's saving well above 0 s, and on macOS the lane is 85.1% of the
  job per run at the median (`e1-release-guard-macos-6`).
- Restore-state re-check (run 51986491892, the pull-request run of PR
  #345's branch, its integration jobs from attempt 1, read with
  `mise run measure:ci-run -- 51986491892` on 2026-12-26 (UTC)): both
  integration jobs restored `main`'s entries with a full match
  (`v0-rust-c261ba7c…-test-integration-Linux-x64-b1c81373-6f165db2` and
  `v0-rust-c261ba7c…-test-integration-Darwin-arm64-e4753c4d-6f165db2`)
  and saved nothing. Release-guard took 333.6 s of a 417 s job on
  ubuntu (slow class, single-core 0.0923 s), in line with E1's
  slow-class baseline median of 341.9 s, and 722.8 s of an 844 s job on
  macOS, above `e1-release-guard-macos-6`'s baseline range of
  397.2–671.5 s. Third-party units
  compiled in the lane are not observable in an unmodified run, since
  pytest captures the lane's cargo output: every `Compiling` line in either job's log
  belongs to `build:cli:dev`, `build:server:dev` or
  `test:integration:visualiser`, all workspace crates. The evidence that
  the lane's third-party units restore warm stays E1's diagnostics,
  which saw none compiled; Phase 6 checks the candidate arms again.
- Probe precision: until the probe-precision follow-up of
  PP-1075, PP-1076, lands, the speed classes cannot reliably judge
  differences under about 10%; PP-1022 does not wait for it, on the
  user's decision. The ubuntu lower bounds, 61.6 s fast and 85.6 s
  slow, lie above 10% of each class's fresh job median (34 and 42.2 s).
  The macOS lower bound, 10.6 s, lies far below 10% of the job, about
  69 s of `e1-release-guard-macos-6`'s 690.5 s (78 s of the fresh
  baseline's 781 s). The confirmation re-run and Phase 5's measured
  canary residual were expected to raise it; they did not, since the
  re-run ran no without-lane arm and its smallest lead, 54 s, matches
  the provisional 53 s. Only the extrapolated contention relief puts the
  macOS range above the line: with no relief the saving is the lead
  less the canary lane's residual, at most about 69 s at the median, so
  the experiment can show a macOS saving only if the relief is real, and
  cannot falsify the 10.6 s lower bound, a difference the one macOS
  class cannot judge.
- Revisit rule (Phase 3, step 4, of the PP-1022 plan): the confirmation
  re-run disagrees if its without-lane saving's median differs from the
  provisional by more than 10% (on macOS, from the derived and
  provisional 231–235 s),
  if the builds fall below 80% of the lane, or if the recommended macOS
  design changes as a result; on disagreement the macOS design returns
  to the user. If the re-run stalls, the work item's stall or pause
  clock of five working days applies and is recorded with its evidence.
- Revisit rule applied to `e1-release-guard-macos-6` (2026-12-27): it
  does not disagree, so the macOS design does not return to Phase 2.
  The builds are 97% of the lane (96–98%), above 80%. The recommended
  macOS design stays (b): the canary lane costs seconds and keeps the
  native Mach-O check, so it beats no change at any positive J. The
  first test cannot be applied as written, since the re-run measured no
  without-lane saving; the provisional's own derivation, rerun on the
  re-run's lane median, gives 222.5–226.7 s, 3.5–5.3% below 231–235 s,
  inside 10%. The derivation above, which counts the lead as a saving
  of its own, raises the upper end to 266–269 s, 13–16% above, a change
  of method rather than of measurement, and one that moves only the
  upper end, upward; the lower end, 54 s, is unchanged from the
  provisional 53 s. The final approval is asked with both facts in
  view: J on macOS is derived, and its lower bound cannot be judged.
- Risks for the experiment: one failed repetition rules out a slug, and
  the design-automation daemon tests still fail on macOS after PP-1074
  (#345). In `e1-release-guard-macos-6`'s baseline repetition 11
  (52048879165) "links names the current page and resolves same-origin
  paths" (`daemon-runtime.test.js:149`) and "navigate then snapshot
  returns the page as an ARIA snapshot" (`test-run.js:158`) each timed
  out at 30 s, the base's own code, the flake that surfaced as `socket
  hang up` in `e1-release-guard-macos-3` and `-5`. It failed 1 of the
  17 repetitions that ran to an end, so `release-guard-canary-macos` may
  well lose a slug to it before landing 5 per arm.
- Decisions, the user's, given on 2026-12-26 (UTC), each with its reason:
  - Decision 1, the design per OS (2026-12-26): (b), the canary, on both
    OSes, as recommended; the time goes to a workspace compile the canary
    never does.
  - Decision 2, a macOS pull-request release-profile check (2026-12-26):
    yes, the canary on macOS too, as recommended; it costs seconds and
    covers a native Mach-O link and `-C strip` on the host toolchain.
  - Decision 3, a job of its own (2026-12-26): not applicable under (b),
    as recommended; the lane stays in `test-integration`.
  - Decision 4, property 4's build-stamp half (2026-12-26): the
    release-path launcher check, as recommended, solved fully in this
    change together with decision 6; a kept release launcher build would
    bring back most of the workspace compile, and no open work item
    covers the build-stamp, cross-link or four-launcher gaps, so the user
    would rather close them now.
  - Decision 5, scanning the cross-compiled canary (2026-12-26): in this
    change, reversing the recommendation; `cli_cross_compile` scans a
    `zigbuild`-linked test-loopback canary on each release triple, since
    that closes the `zigbuild` link-path gap no check covers today.
  - Decision 6, every staged launcher's build timestamp (2026-12-26): in
    this change, reversing the recommendation, with
    `std::hint::black_box` around the launcher's build timestamp as
    around its commit; the release-path build-stamp check then observes
    all four launchers instead of inferring three.
  - Decision 7, calibration (2026-12-26): the committed ubuntu classes
    stay in force and the grouping figure moves to the sibling item
    `draft-pve89h` (promoted to PP-1100 on 2026-12-29), as recommended;
    placement reads only the probe.
  - Decision 8, the macro defining `TEST_LOOPBACK_MARKER` unnamed at the
    call site (2026-12-26): accepted as a residual, as recommended; the
    launcher's `tracing::warn!` needs the name and the seam's structural
    test forbids any other definition.
  - Decision 9, delivery (2026-12-26): both OSes in one pull request, as
    recommended; the change is one lane run by one job on both OSes.
  - Decision 10, the harness (2026-12-26): no change, as recommended, so
    neither PP-1064 nor a new item; the lane keeps its name and job, and
    `--job test-integration` judges it today.
  - Decision 11, the cache rule and `--config` profile overrides
    (2026-12-26): widen the guard in this change. The rule in
    `tests/unit/tasks/rust_cache_rules.py` that refuses `CARGO_PROFILE_*`
    environment assignments in `tasks/` reads only environment
    assignments, so the cross-compiled canary's `--config
    profile.release.debug-assertions=true`, and any later `--config`
    that sets a profile key, escapes it. The rule now also refuses a
    `--config` that sets, or may set, a `profile` key in every argument
    form `tasks/` writes, with one named exception for the canary's
    override, admitted once, in a command selecting the canary and its
    own target dir, while the canary compiles workspace members alone;
    the environment-assignment detection is unchanged.
  - Decision 12, the cache rule and further `--config` overrides
    (2026-12-26): widen it further, on the user's decision ("Yes,
    widen"). Besides a `profile` key, the rule refuses a `--config`, in
    every argument form it reads, that sets or may set `build.rustflags`,
    `build.rustdocflags`, `target.<triple>.rustflags` (any triple or
    `cfg(...)` table), `build.incremental` or `build.target`, the
    `--config` forms of the settings its environment form already
    refuses. A value it cannot read stays refused. The canary's override
    stays the one named exception, unwidened.
- Final approval, the user's, given on 2026-12-27 (UTC) ("Go with your
  recommendation on PP-1022"), of this note as finalised with
  `e1-release-guard-macos-6`'s figures, each question answered as
  recommended:
  - Decision 13, the design per OS (2026-12-27): option (b), the canary
    lane inside `test-integration`, on both ubuntu and macOS, delivered in
    one pull request; decisions 1 to 12 unchanged. Approved.
  - Decision 14, the predictions and falsifiers (2026-12-27): ubuntu fast
    class 61.6–95.6 s and slow class 85.6–119.6 s per run; macOS 10.6 s to
    about 258–262 s per run, derived, with only the lane's 54–84 s lead
    over the last other task measured; merge-to-prerelease about 8–40 s
    added, falsified if the new checks' separately timed work exceeds
    22 s in any of the first three post-merge prereleases. Approved.
  - Decision 15, macOS stays on (b) although its saving cannot be shown
    for certain (2026-12-27): approved; the canary lane costs seconds and
    keeps the native Mach-O check, so it beats no change at any positive
    job saving, even one the one macOS class cannot judge.
  - Decision 16, the design-automation daemon flake before the macOS
    experiment (2026-12-27): option A, run the experiment now and fix the
    flake in parallel as its own item, `draft-adaz61` (in progress),
    chosen.
- 2026-12-28 (UTC): the user approved the gate change in PR #358 for
  merge (approval recorded in the design note at the user's request).
- 2026-12-28 (UTC): the user decided to amend the merged gate change
  entry for PR #358 to list its own 8 renames, 4 per OS, in
  `test_release.py` and `test_build.py` (option A). Re-run over the same
  three runs, `measure:check-coverage` reports 312 missing references
  instead of 320, none in the release-guard lane or from PR #358.
- 2026-12-28 (UTC): the user decided that the 312 missing references
  ordinary commits removed or renamed since the baseline commit
  `5682cc35` go to a new item, PP-1095, which records them or moves
  the coverage baseline forward (option A); PP-1022's
  `measure:check-coverage` criterion stays open, waiting on it.
  Corrected on 2026-12-29 (UTC), from PP-1095's research: not all 312
  came from ordinary commits. 16 CI-change commits dropped 304 of them,
  3 ordinary commits dropped 7, and 1, a `test:unit:frontend` name, is a
  misread in the CI log. The research is
  `meta/research/codebase/2026-12-29-PP-1095-baseline-references-dropped-since-the-baseline.md`,
  which lands with PP-1095's change.
- 2026-12-28 (UTC): the user decided to accept the stand-in evidence
  for the asset-scan criterion (option A): the same 135 asset names on
  both releases, the scan's code path unchanged by PR #358, and no
  `TEST_LOOPBACK_MARKER` in any of the 48 attached binaries of either
  release. A new item, PP-1096, makes the scan name each asset it
  checks when it passes and cover the attached visualiser servers.
- 2026-12-28 (UTC): the user decided to accept the ledger convention
  change in PR #362: a gate change entry amended after its pull request
  merged carries one dated note above its fields saying when, on whose
  decision and why.
- 2026-12-29 (UTC): the user decided that the 22 s merge-to-prerelease
  falsifier is judged by the reading the plan defines (option A): read
  as defined, the three post-merge prereleases took at most 15.6 s,
  then 5.6 s and 4.6 s, so it does not fire. The readings measured as
  5.6 was (22.6, 13.9 and 12.9 s) stay recorded as context, not as the
  falsifier's figure.
- 2026-12-29 (UTC): the user decided the pull-request comparison's
  before side (decision 1, option B): the 12-run fresh baseline, with
  PR #358's own run 52288254054 left out. The user signed off on the
  result: "the change clearly produces an improvement".
- 2026-12-29 (UTC): the user decided that each task the pull-request
  comparison flags as regressed is checked against its test counts
  (decision 2, option C), from the regression analysis of 2026-12-29.
  A rise explained by other pull requests' test growth is not a
  shortfall. Nor is one explained by contention or noise:
  `test:unit:frontend-licenses`, `deps:install:docs-playwright`, and
  macOS's `test:integration:hooks`, `test:integration:eval-fixtures`
  and `test:integration:design-automation`. Each task's cause is
  recorded in the "Post-merge, the pull-request comparison" item below.
- 2026-12-29 (UTC): the user decided that PR #358's own slowdown of the
  existing rust-cache rule tests in `test:unit:tasks` is a shortfall
  (decision 2b, option A). It is about +45 s on ubuntu's fast class and
  +67 s on macOS. The user declined the revert, because the net effect
  is a large saving: about 80 s per run in ubuntu's fast class and
  179 s on macOS. Follow-up items for the unit-test optimisations are
  being raised.
- 2026-12-29 (UTC): the user decided that four flagged macOS tasks the
  regression analysis does not cover are noise (option A):
  `test:e2e:visualiser`, `test:integration:visualiser`,
  `test:unit:frontend` and `build:frontend`. Each has the same test
  count on both sides, every after median lies inside the before range,
  and no pull request in #359 to #366 touched them.
- 2026-12-29 (UTC): the user decided that #358's own 284 added tests,
  about 21 s per run in ubuntu's fast class and 30 s on macOS in
  `test:unit:tasks`, are covered by decision 2b too (option A): a
  shortfall caused by #358, with the revert declined because of the net
  saving. The shortfall is #358's two effects, the slower existing
  rust-cache rule tests and the new tests. PP-1106, "Parse each task
  module once in the rust-cache rule analysis", is the follow-up that
  speeds up both.
- 2026-12-29 (UTC): the user approved PP-1095's 16 retrospective gate
  change entries as they are (option A), including the D26 judgement
  calls: `1a9b6e5a68dc`'s queued in-flight case and `8b0b6d6ddd99`'s 4
  re-parametrised cases recorded as removed.
- 2026-12-30 (UTC): the user decided that the merge-to-prerelease
  comparison is judged by working time, without queue and lock waits
  (option A), and on the like-for-like figure, against the 6 runs after
  PR #335. Its rise of 155.5 s, over the 42 s limit, is a shortfall. A
  revert was proposed and the user declined it, because it would lose a
  larger saving on every pull request, and decided that the item then
  closes. The user chose this when told that about 57 s of the rise was
  not explained. The review of PR #386 then showed that this figure does
  not hold: the unexplained part is not quantified (the comparison's
  item below gives the figures). Told this the same day, and that the
  unexplained part can be larger, the user kept the decision (option A).
- Sibling items, raised on 2026-12-26 under the split rule:
  `draft-r8d055`, "Share the test-loopback seam across the seamed
  binaries", which blocks PP-1022; and `draft-pve89h` (promoted to PP-1100 on
  2026-12-29), "Group runner speed calibration on a compile-heavy figure",
  coordinated with PP-1065, which does not, and which takes over PP-1022's calibration
  criterion, so PP-1022 closes without waiting on it. Both are local drafts under provisional IDs:
  Linear was unreachable when they were raised, and `/sync-work-items`
  promotes them onto tracker keys, which replace these IDs here.
- Fresh baseline (Phase 3, read on 2026-12-26 (UTC) with `mise run
  measure:ci-run -- <run-id>`, each run's latest attempt): every
  pull-request run of `main.yml` created after #335 merged
  (2026-12-24T14:57:21Z, `1bc0f728`) that ended green, 12 runs. Each
  qualifies as `measure:ci-run` judges it, its merge commit contains
  `1bc0f728` (GitHub's compare, `behind_by` 0), every integration job
  ran on 4 CPUs (ubuntu) or 3 (macOS), and every integration job ran on
  runner image `ubuntu-26.04` version `20261214.36.1` or
  `macos-26-arm64` version `20261215.0569.1`, read from its set-up log.
  Per run, as run/attempt: ubuntu speed class (single-core figure),
  release-guard's `Finished in`, `test-integration`'s execution time;
  macOS release-guard, `test-integration`; the critical path's jobs
  and probe-free time:
  - 52001231885/3: fast (0.0774 s), 229.78 s, 318 s; 650.47 s, 1049 s;
    macOS unit tests, 1272 s
  - 51986491892/3: slow (0.0923 s), 333.6 s, 417 s; 722.84 s, 844 s;
    macOS E2E tests, 342 s
  - 51972426322/3: fast (0.0569 s), 267.59 s, 340 s; 681.01 s, 793 s;
    macOS integration tests, 797 s
  - 51799610741/1: fast (0.0712 s), 236.03 s, 308 s; 648.5 s, 766 s;
    macOS unit tests, 1496 s
  - 51792638763/1: fast (0.071 s), 271.8 s, 557 s; 698.6 s, 815 s;
    macOS unit tests, 1363 s
  - 51792499470/1: slow (0.0921 s), 354.76 s, 423 s; 692.89 s, 815 s;
    macOS unit tests, 991 s
  - 51776760739/2: fast (0.0751 s), 272.81 s, 369 s; 443.44 s, 533 s;
    macOS E2E tests, 304 s
  - 51667514177/4: slow (0.0937 s), 361.95 s, 421 s; 644.08 s, 781 s;
    macOS integration tests, 785 s
  - 51657706435/2: slow (0.091 s), 359.36 s, 428 s; 601.51 s, 717 s;
    macOS integration tests, 719 s
  - 51657597778/3: slow (0.0907 s), 347.45 s, 422 s; 641.36 s, 737 s;
    macOS unit tests, 1320 s
  - 51646611312/1: fast (0.0782 s), 233.02 s, 322 s; 585.24 s, 661 s;
    macOS unit tests, 1240 s
  - 51610570646/2: fast (0.0703 s), 282.56 s, 375 s; 1300.11 s, 1425 s;
    macOS integration tests, 1428 s
- Fresh baseline, medians: ubuntu fast class (7 runs) `test-integration`
  340 s (308–557 s), release-guard 267.59 s (229.78–282.56 s); ubuntu
  slow class (5 runs) 422 s (417–428 s), release-guard 354.76 s
  (333.6–361.95 s); every ubuntu run placed by `speed-calibration-ubuntu-2`,
  so no conditional blocker applies. macOS, one class, 11 runs:
  `test-integration` 781 s (533–1049 s), release-guard 648.5 s
  (443.44–722.84 s), 83% of the job. 51610570646's macOS integration job
  is left out of the macOS medians: it restored no cache entry (no
  match, a new entry saved), so its lane compiled cold, a condition no
  experiment arm runs under; with it the medians are 787 s and
  649.485 s. Every other integration job restored a full match. The
  ubuntu medians agree with E1's baseline arm (342 and 427 s); macOS's
  lie above `e1-release-guard-macos-6`'s baseline medians of 690.5 and
  594.9 s, within its ranges (472–788 s, 397.2–671.5 s).
- Critical path in the fresh baseline: in every first attempt it is the
  macOS unit tests, 991–1496 s. The paths ending in the macOS
  integration or E2E job belong to re-run attempts, whose path covers
  only that attempt's jobs, so `test-integration` still ends no
  pull request's critical path on either OS.
- Saving figure, both OSes: the baseline side's median
  `job:test-integration` less the candidate side's, within a speed
  class, in runner-seconds per run: in the experiment
  `job:release-guard-canary-ubuntu / ubuntu-latest` in the fast and slow
  classes of `speed-calibration-ubuntu-2`, and
  `job:release-guard-canary-macos / macos-latest` in macOS's one
  uncalibrated class; in the pull-request comparison `job:Run
  integration tests (ubuntu-latest)` and `job:Run integration tests
  (macos-latest)`. `test-integration` is the only job under test, so it
  is the longest job of every experiment run after the change.
- Predicted saving, ubuntu (Phase 3, C from Phase 5): the job saving per class is the smaller of E1's measured
  without-lane saving (fast 103 s, slow 130 s) and the fresh baseline's
  median less the without-lane arm's (fast 340 − 239 = 101 s, slow
  422 − 297 = 125 s): fast 101 s, slow 125 s. The canary lane's residual
  is at most twice the non-build share, 16.1 s (release check 10.7 s,
  pytest's start-up 4.8 s, the scan and stamp checks 0.6 s), plus C, the
  canary's two builds and its fidelity check measured locally in Phase 5
  with the canary and seam cleaned from the target dir. Lower bound:
  the job saving less 2 × (16.1 s + C), fast 68.8 s − 2C, slow
  92.8 s − 2C. Upper bound: the job saving less the smallest release
  check observed, 5.4 s, fast 95.6 s, slow 119.6 s. The lower bounds stay
  above 10% of the fresh job medians (34 s fast, 42.2 s slow), the
  smallest difference the speed classes can judge, while C is at most
  17.4 s.
- C, measured in Phase 5 on Apple silicon (three runs, the canary and
  seam cleaned from the target dir by the lane's own fixture, the
  five-crate check warm): 2.2–2.4 s of pytest, 3.3–3.6 s for the whole
  `test:integration:release-guard` task. C is taken as 3.6 s, the
  largest whole-task figure, so the bounds are: fast 68.8 − 7.2 =
  61.6 s to 95.6 s, slow 92.8 − 7.2 = 85.6 s to 119.6 s, both lower
  bounds above the 34 s and 42.2 s the classes can judge. The figure
  leans two ways. Apple silicon compiles faster per core than an
  `ubuntu-latest` runner, so the runner's C is likely larger and, on
  that account, the lower bound optimistic. Against that, 3.6 s is the
  whole task, which also counts pytest's start-up, the release check
  and the scan that the 16.1 s already holds, so part of it is counted
  twice, which is conservative. The lower bound stays judgeable while
  the runner's C is at most 17.4 s, 4.8 times the local figure.
- Falsifier, ubuntu: the measured saving, in `release-guard-canary-ubuntu`
  or in the pull-request comparison, below the lower bound in any
  judged class.
- Predicted saving and falsifier, macOS (Phase 3, J derived above from
  `e1-release-guard-macos-6`, C = 3.6 s from Phase 5): the lower bound
  is J's lower end less 2 × (18.1 s + C), 54 − 43.4 = 10.6 s (25.6 s
  from the median lead of 69 s); the upper bound J's upper end less the
  smallest release check of `-3` to `-5`, 7.7 s, about 258–262 s. So
  about 11–262 s per run, derived. The fresh baseline cannot stand in
  for the missing arm's other side: 781 s less an unmeasured without-lane
  median is still J. The 18.1 s non-build share (8.4 + 9 + 0.7 s) is
  kept: the re-run's release check (8.7 s median), start-up (7–14 s)
  and checks after the last build (0.3–4.3 s) sit around it at the
  median, and at their largest (29.3 s) would take the lower bound below
  0 s. Against what the user approved on 2026-12-26 (about 15–225 s,
  its upper end raised to about 235–239 s by the fresh lane median, its
  lower end 9.6 s once C = 3.6 s), the lower bound is unchanged in
  substance and the upper end rises by counting the lead separately.
  The falsifier is the measured saving, in `release-guard-canary-macos`
  or in the pull-request comparison, below 10.6 s in the one class; a
  saving below about 69 s leaves that class unjudged, so the falsifier
  can fire only on a judged result.
- Merge-to-prerelease prediction and falsifier, both OSes: as derived
  in the "Merge-to-prerelease change" item above, about 8–40 s added to
  `prerelease:prepare`, replaced by 5.6's local measurement when it
  lands; falsified when the four canary cross-compiles and scans and
  the launcher checks exceed 22 s in any of the first three post-merge
  prereleases, with the 8-run merge-to-prerelease comparison kept as a
  coarse check.
- The experiment (Phase 6, pushed 2026-12-27 from 07:37 UTC with
  `mise run ci-experiment:push -- --slug release-guard-canary-ubuntu
  --base 35e6e833… --candidate 8f439ddf… --job test-integration --os
  ubuntu-latest`, no `--save-caches`): the harness's target of 5 landed
  repetitions per arm in one speed class was met in the fast class
  after 10 baseline and 6 candidate repetitions, all of which passed.
- Release-guard's lane in the fast class: median 240.88 s
  (225.96–291.81 s) in the baseline, 30.46 s (29.25–33.89 s) in the
  candidate. The candidate's lane, about 30 s, sits inside the residual
  bound the prediction used, 2 × (16.1 s + 3.6 s) = 39.4 s.
- The other integration tasks ran faster in the candidate, the
  contention relief the without-lane arm showed (fast-class medians:
  `build:cli:dev` 88.55 → 59.6 s, `test:integration:tasks` 208.85 →
  149.63 s, `test:integration:skill-invocation` 156.93 → 115.98 s,
  `test:integration:conformance` 125.53 → 84.5 s).
- The critical path of every experiment run is its gate job followed by
  the one `test-integration` repetition under test, so the job under
  test is the longest job of each run in both arms.
- Third-party crates restore warm in the candidate: the canary adds a
  workspace member, so the candidate's `Cargo.lock` gives a rust-cache
  key (`…-37727a99`) that `main` never saved, and every candidate
  repetition restored `main`'s `…-a5b9007e` entry by prefix match
  where every baseline repetition matched it fully. `measure:ci-run`
  counts no third-party crate compiled in any task of any repetition of
  either arm, and the candidate's lane took about 30 s, where a cold
  five-crate release check alone would compile the whole dependency
  graph.
- Coverage: `measure:check-coverage` counts only `main.yml` runs for
  `pull_request` or `push` and scheduled runs of other workflows, so it
  lists both candidate runs apart ("not a run of a pipeline or a
  scheduled workflow") and judges nothing from them. The candidate's
  release-guard lane was checked against the Gate change entry by hand
  instead: in each of the 6 candidate repetitions it ran 13 tests, every
  replacement the entry names for `test:integration:release-guard` on
  ubuntu among them and none of the 11 references it replaces, beside
  the 5 unchanged five-crate release checks. The check over named
  post-change `main.yml` runs is Phase 7's.
- The experiment candidate is not the gate change revision itself. The
  gate change moves four `tasks/ci_experiment/` modules' `utc_now`
  import from `.wall_clock` to `tasks.shared.clock` (two identical
  functions), and `ci-experiment:push` refuses an attempt whose tree
  differs from the base's under `tasks/ci_experiment/`, since the gate
  runs from the attempt's own tree. `8f439ddf` is `3718555e` with that
  directory restored to the base's, so the only difference from the
  gate change is which of the two identical `utc_now` functions four
  harness modules import, none of which `test-integration` runs.
- Required checks, read on 2026-12-28 (UTC) from the `Default` ruleset
  (18227251, active) with `gh api repos/atomicinnovation/accelerator/rules/branches/main`:
  the one required status check is still `CI passed`, unchanged by this
  change, which adds, renames and moves no job. In `main.yml`,
  `prerelease` needs `test-integration` directly, `approve-release`
  needs `prerelease` and `release` needs `approve-release`, so a failing
  release-guard lane stops both; no job on that chain has an `always()`
  condition, only `ci-passed` does, and its `if:` on `push` alone does
  not let a job run after a failure in its `needs`.
- Post-merge, prerelease 1 of 3 (2026-12-28, UTC): PR #358 merged as
  `d66ee540`; its `main` run 52295065038 reached `prerelease` on
  attempt 3 (attempts 1 and 2 skipped it after macOS test jobs were
  cancelled at 15 minutes and `CI passed` failed, nothing on the
  release path: on attempt 1 the macOS unit, integration and E2E jobs
  and the darwin-arm64 runtime smoke, on attempt 2 the macOS unit
  (161739139677) and E2E (161739139555) jobs), and job 161770384775,
  "Create prerelease", succeeded
  (13:50:18–14:28:20), cutting `v1.24.0-pre.146`. Read from its log:
  - the cross-compiled canary scan printed `test-loopback scan: sees
    the canary's marker on <triple>` for all four triples, at 14:02:33
    (`aarch64-apple-darwin`), 14:05:19 (`x86_64-apple-darwin`),
    14:08:03 (`aarch64-unknown-linux-musl`) and 14:10:35
    (`x86_64-unknown-linux-musl`), each after its triple's shipped
    cross-compile; the canary builds' `Finished` lines report 0.73,
    0.58, 0.64 and 0.57 s, so they compiled the seam and canary afresh
    in the canary's own target dir, on top of a warm dependency cache;
  - `assert_staged_launchers_built_from` passed: it prints nothing on
    success, and the build-stamp checks after it ran;
  - the host launcher check printed `build stamp:
    accelerator-darwin-arm64 reports 2026-12-28T14:00:21.288681000Z`,
    inside that triple's shipped cross-compile (13:59:41–14:02:28), and
    the four-launcher check `build stamp: all 4 staged launchers in
    window`, both at 14:10:35.243;
  - the separately timed work, read as defined (the canary builds'
    `Finished` durations, each canary's `Finished` line to its scan's
    line, and the last scan's line to the four-launcher line): 2.52 s
    of canary builds, then 2.42, 2.22, 2.16 and 6.32 s to the scan
    lines, the last including the launcher checks, 15.6 s in all,
    **under** the 22 s bound, so the falsifier does not fire on this
    prerelease. Measured instead as 5.6 was, from each
    shipped build's `Finished` line to the scan's line, it is 5.05,
    4.39, 4.66 and 8.48 s, 22.6 s with the launcher lines, 0.6 s
    **over** the bound; that window also holds the shipped build's own
    cache-guard check (0.2 s a triple), the shipped binaries' staging
    checks and, on the last triple, the commit check, all of which
    were there before the change;
  - the success lines are not flushed when printed. On a pipe Python
    buffers them, and they reach the log when the next cargo build's
    first line flushes stdout (each scan line lands 10–25 ms before the
    next triple's first `Compiling` line), or, for the last triple and
    the two launcher lines, together at 14:10:35.243. Each scan's
    timestamp so carries the next cargo start-up (about 2 s, as the
    canary's own start-up shows), and the launcher checks cannot be
    told apart from the last scan in this log; the as-defined reading
    is an upper bound for the scans and omits each canary command's own
    start-up, which falls in the same unlit gap as the staging checks.
    Against the last prerelease before merge
    (`v1.24.0-pre.145`, job 161633981128, the same rust-cache key prefix
    fully restored), the time from each of the four shipped launcher
    cross-compiles' `Finished` line to the next build's first line or
    the task's end rose from 20.5 s (4.67, 4.39, 4.04, 7.36 s) to 22.9 s
    (5.06, 4.40, 4.68, 8.79 s), about 2.5 s for everything the change
    added there; `v1.24.0-pre.143` (job 160978252203) gave 15.5 s, so
    the two prereleases before the merge differ by 5 s and the 2.5 s is
    indicative only. The verdict for this prerelease rests on the
    as-defined reading taken from buffered timestamps, so it is
    provisional; prereleases 2 and 3 print the success lines flushed,
    and their readings are exact;
  - `prerelease:prepare`'s step took 18 min 41 s (1121 s; mise's
    `Finished in 1110.83s`), against 21 min 01 s (`v1.24.0-pre.145`,
    run 52238986961/2, job 161633981128), 48 min 45 s
    (`v1.24.0-pre.144`, run 52227536253/1, job 161516345518, no
    rust-cache entry restored) and 20 min 21 s (`v1.24.0-pre.143`, run
    52060325013/1, job 160978252203) before the merge: no rise is
    visible, as predicted, and all three warm ones sit far under the
    72.0-minute median the prediction was set against;
  - rust-cache restored `main`'s
    `…-prerelease-Darwin-arm64-3eccf5f7-a538fb67` entry by prefix, not
    a full match (`ACCELERATOR_RUST_CACHE_HIT=false`), since the canary
    changed `Cargo.lock`, and saved the new key's entry after the job,
    as the migration notes expected;
  - no other warning beyond those every prerelease before the merge
    shows (the Node.js 20 deprecation for `actions/download-artifact`,
    npm's engine warnings and vite's chunk-size notice); the job's
    annotations step printed none.
- Post-merge, prerelease 2 of 3 (2026-12-29, UTC): PR #363 merged as
  `53b6f803`; its `main` run 52413245303 reached `prerelease` on
  attempt 1, and job 162143519568, "Create prerelease", succeeded
  (00:38:45–01:18:44), cutting `v1.24.0-pre.147`. It is the first
  prerelease to print the success lines with `flush=True`. Read from
  its log:
  - the cross-compiled canary scan printed `test-loopback scan: sees
    the canary's marker on <triple>` for all four triples, at
    00:54:14.011 (`aarch64-apple-darwin`), 00:57:31.090
    (`x86_64-apple-darwin`), 01:01:36.152
    (`aarch64-unknown-linux-musl`) and 01:05:27.195
    (`x86_64-unknown-linux-musl`), each after its triple's shipped
    cross-compile; the canary builds compiled the seam and canary
    afresh, their `Finished` lines reporting 1.03, 0.66, 1.30 and
    0.83 s;
  - `assert_staged_launchers_built_from` passed silently, the
    build-stamp checks after it running;
  - the host launcher check printed `build stamp:
    accelerator-darwin-arm64 reports 2026-12-29T00:51:32.274928000Z`,
    inside that triple's shipped cross-compile (00:50:41–00:54:10), at
    01:05:27.498, and the four-launcher check `build stamp: all 4
    staged launchers in window` at 01:05:28.845;
  - the timings are exact: each scan line lands 21–69 ms after its
    canary's `Finished` line and 2.7–3.4 s before the next
    triple's first `Compiling` line, the two launcher lines carry
    timestamps of their own, and the 6.7 s of pre-existing work after
    them (`_assert_assembled_matches_pins`, the debug archives and the
    notices) now lies outside the window, where in prerelease 1 it sat
    inside the last flush. The as-defined reading still omits each
    canary command's start-up before its first `Compiling` line, which
    shares a silent 1.6–2.4 s gap with the shipped binaries' staging
    checks; the canary's `Finished` duration covers its start-up only
    in part;
  - the separately timed work, read as defined: 3.82 s of canary
    builds, then 0.02, 0.05, 0.07 and 0.03 s to the scan lines and
    1.65 s from the last scan to the four-launcher line, 5.6 s in all,
    **under** the 22 s bound, so the falsifier does not fire on this
    prerelease. Measured as 5.6 was, from each shipped build's
    `Finished` line to the scan's line, it is 3.13, 2.26, 3.52 and
    3.34 s, 13.9 s with the launcher lines, also under the bound.
    Against prerelease 1 the as-defined reading fell by 10.0 s (15.6 →
    5.6 s) and the 5.6-style one by 8.7 s (22.6 → 13.9 s), nearly all
    of it the buffering prerelease 1's timestamps carried; the canary
    builds themselves rose by 1.3 s (2.52 → 3.82 s);
  - the time from each shipped launcher cross-compile's `Finished`
    line to the next shipped build's first line or the task's end, the
    window read against `v1.24.0-pre.145`, is 29.7 s (6.52, 4.98,
    6.53, 11.68 s), against 22.9 s in prerelease 1 and 20.5 s in
    `v1.24.0-pre.145`. The 30% rise over prerelease 1 matches the
    whole task's (1443 s against 1111 s) and lies mostly in the
    pre-existing cargo start-ups and staging, the new work's exact
    reading being 5.6 s, so it reads as a slower job rather than a
    cost of the change;
  - `prerelease:prepare`'s step took 24 min 18 s (1458 s; mise's
    `Finished in 1443.07s` for the task), against 18 min 41 s in
    prerelease 1 and 21 min 01 s and 20 min 21 s in the warm
    prereleases before the merge (`v1.24.0-pre.145`,
    `v1.24.0-pre.143`). The task's 332 s rise over prerelease 1 (1443 s
    against 1111 s) is in the
    shipped builds: the four CLI cross-compiles took 867 s against
    632 s and the four server cross-compiles 482 s against 404 s,
    313 s together, with the same 256 `Compiling` lines and no
    third-party crate compiled; the speed probe read all-core 0.688 s
    (0.674 s in prerelease 1), single-core 0.101 s (0.114 s) and
    memory 0.085 s (0.070 s). It is the slowest warm prerelease since
    the merge, still far under the 72.0-minute median the prediction
    was set against, and not attributable to the change;
  - rust-cache restored `…-prerelease-Darwin-arm64-3eccf5f7-5c4b350f`
    as a full match (`ACCELERATOR_RUST_CACHE_HIT=true`), the entry
    prerelease 1 saved, and its post step reported `Cache up-to-date.`;
    the cargo cache guard found 2 entries on `main` under the prefix,
    against 1 in prerelease 1;
  - no warning beyond those prerelease 1 shows (the Node.js 20
    deprecation for `actions/download-artifact`, npm's engine warnings,
    vite's chunk-size notice and the same Python and Node deprecation
    lines); the job's annotations step printed none.
- Post-merge, prerelease 3 of 3 (2026-12-29, UTC): PR #365 merged as
  `d586e6c2`, changing only the `explore-pr` skill, `CLAUDE.md` and the
  Linear sync record, nothing on the release path; its `main` run
  52505697574 reached `prerelease` on attempt 1, and job 162457197326,
  "Create prerelease", succeeded (11:40:33–12:15:45), cutting
  `v1.24.0-pre.148`. Read from its log:
  - the cross-compiled canary scan printed `test-loopback scan: sees
    the canary's marker on <triple>` for all four triples, at
    11:54:17.728 (`aarch64-apple-darwin`), 11:56:58.287
    (`x86_64-apple-darwin`), 11:59:49.431
    (`aarch64-unknown-linux-musl`) and 12:02:36.397
    (`x86_64-unknown-linux-musl`), each after its triple's shipped
    cross-compile; the canary builds compiled the seam and canary
    afresh, their `Finished` lines reporting 0.67, 0.72, 0.62 and
    0.78 s;
  - `assert_staged_launchers_built_from` passed silently, the
    build-stamp checks after it running;
  - the host launcher check printed `build stamp:
    accelerator-darwin-arm64 reports 2026-12-29T11:52:09.170353000Z`,
    inside that triple's shipped cross-compile (11:51:30–11:54:14), at
    12:02:36.627, and the four-launcher check `build stamp: all 4
    staged launchers in window` at 12:02:37.702;
  - the timings are exact, as in prerelease 2: each scan line lands
    99–132 ms after its canary's `Finished` line and 1.8–2.8 s before
    the next triple's first `Compiling` line, and the two launcher
    lines carry timestamps of their own;
  - the separately timed work, read as defined: 2.79 s of canary
    builds, then 0.13, 0.13, 0.10 and 0.11 s to the scan lines and
    1.31 s from the last scan to the four-launcher line, 4.6 s in all,
    **under** the 22 s bound, so the falsifier does not fire on this
    prerelease. Measured as 5.6 was, from each shipped build's
    `Finished` line to the scan's line, it is 2.77, 2.80, 2.94 and
    3.04 s, 12.9 s with the launcher lines, also under the bound.
    Against prerelease 2 the as-defined reading fell by 1.08 s (5.64 →
    4.56 s) and the 5.6-style one by 1.05 s (13.90 → 12.85 s); the
    canary builds fell by 1.03 s (3.82 → 2.79 s) and the launcher
    checks by 0.35 s (1.65 → 1.31 s), while the four gaps from a
    canary's `Finished` line to its scan rose by 0.30 s together
    (0.03–0.11 s each);
  - the time from each shipped launcher cross-compile's `Finished`
    line to the next shipped build's first line or the task's end is
    26.2 s (4.59, 5.56, 5.15, 10.86 s), against 29.7 s in prerelease
    2, 22.9 s in prerelease 1 and 20.5 s in `v1.24.0-pre.145`;
  - `prerelease:prepare`'s step took 19 min 53 s (1193 s; mise's
    `Finished in 1178.63s` for the task), against 24 min 18 s in
    prerelease 2, 18 min 41 s in prerelease 1 and 21 min 01 s and
    20 min 21 s in the warm prereleases before the merge
    (`v1.24.0-pre.145`, `v1.24.0-pre.143`). The 265 s fall from
    prerelease 2 is in the shipped builds: the four CLI cross-compiles
    took 648 s against 867 s and the four server cross-compiles 451 s
    against 482 s, 250 s together, with the same 256 `Compiling` lines
    and no third-party crate compiled. The speed probe read all-core
    0.762 s (0.688 s in prerelease 2), single-core 0.112 s (0.101 s)
    and memory 0.078 s (0.085 s), slower on two of the three figures
    in the faster job, so the probe does not explain prerelease 2's
    slow shipped builds either way;
  - rust-cache restored `…-prerelease-Darwin-arm64-3eccf5f7-5c4b350f`
    as a full match (`ACCELERATOR_RUST_CACHE_HIT=true`), and its post
    step reported `Cache up-to-date.`; the cargo cache guard found 2
    entries on `main` under the prefix, as in prerelease 2;
  - no warning beyond those prerelease 2 shows; the job's annotations
    step printed none.
- Post-merge, the 22 s falsifier over the first three post-merge
  prereleases (2026-12-29, UTC): read as defined, the separately timed
  work took 15.6 s (`v1.24.0-pre.146`), 5.6 s (`v1.24.0-pre.147`) and
  4.6 s (`v1.24.0-pre.148`). Prerelease 1's figure was read from
  block-buffered success lines, whose timestamps lag their printing, so
  its as-defined reading is at most 15.6 s; prereleases 2 and 3 are
  exact. The as-defined reading omits each canary command's start-up;
  counting the whole silent gap before each canary build, which also
  holds the shipped binaries' staging checks, prereleases 2 and 3 read
  at most 14.3 s (2.36, 1.57, 2.29 and 2.43 s added) and 12.7 s (2.02,
  1.86, 2.06 and 2.18 s added). None exceeds 22 s, so the merge-to-prerelease falsifier does
  not fire, and every new release-path check passed in all three.
  Measured as 5.6 was, a window that also holds pre-existing work, the
  three read 22.6, 13.9 and 12.9 s, prerelease 1's 0.6 s over the bound
  on buffered timestamps. Its 22.6 s was inflated by success lines
  block-buffered until the next cargo build's first line, which
  `flush=True` in PR #359 fixed, and includes older work PP-1022 did
  not add; the user decided on 2026-12-29 that these readings are
  context and the falsifier is judged as defined.
- Post-merge, the prerelease's `_assert_no_test_loopback` set
  (2026-12-28, UTC): the last prerelease before the merge,
  `v1.24.0-pre.145` (run 52238986961/2, job 161633981128), and the
  first after, `v1.24.0-pre.146` (run 52295065038/3, job 161770384775),
  each attach 135 assets, and `gh release view` lists the same 135
  names for both, so no difference needs explaining. In both, the scan
  runs inside `cli_cross_compile` over `_CLI_RELEASE_BINARIES` on each
  of the four triples, a tuple PR #358 leaves unchanged: 48 binaries a
  prerelease, 44 of them attached (11 names on 4 platforms;
  `accelerator-verify` is staged but attached to neither). The scan
  prints nothing when it passes, so each log shows it only by
  `prerelease:prepare` finishing after every triple's shipped
  cross-compile and staging; `v1.24.0-pre.146`'s also shows the
  canary proof after each. As a read-only check of the attached
  assets themselves, each release's 48 attached binaries (the 44 CLI
  binaries and the 4 visualiser servers) were downloaded with `gh
  release download` and searched for `TEST_LOOPBACK_MARKER`: none
  carries it, in either release. The user accepted this stand-in
  evidence on 2026-12-28 (option A).
- Post-merge, the named post-change run per OS (2026-12-28, UTC): the
  merge's `main` run 52295065038 on `d66ee540`, the first run of the
  merged change, stands in for a separate run on each OS, so no
  experiment run was pushed. Each OS's `test-integration` job ran
  `test:integration:release-guard` with its 13 tests, all passing,
  among them the two canary builds, the marker-removed and marker-added
  canaries, the fidelity check
  (`test_the_canary_is_built_as_the_release_jobs_build_the_seamed_binaries`,
  `test_the_canary_build_used_the_profile_the_fidelity_check_resolved`
  and `test_cargo_applies_the_profile_precedence_the_resolver_models`)
  and the five-crate release `cargo check`:
  - ubuntu: job 161727773824, "Run integration tests (ubuntu-latest)",
    attempt 1, runner image `ubuntu-26.04` `20261214.36.1`; 13 passed
    in 26.02 s, the task finishing in 30.13 s;
  - macOS: job 161739139097, "Run integration tests (macos-latest)",
    attempt 2 (attempt 1's macOS jobs were cancelled at 15 minutes),
    runner image `macos-26-arm64` `20261215.0569.1`; 13 passed in
    79.49 s, the task finishing in 86.86 s.

  The release-path checks the design note puts on the prerelease and
  release jobs, which run on macOS, are shown passing in prerelease 1
  above.
- Post-merge, `measure:check-coverage` (2026-12-28, UTC) over runs
  52288254054/1 (PR #358's last pull-request run, on `9be8eda1`, whose
  tree is the merge `d66ee540`'s), 52295065038/3 (the merge's push to
  `main`) and 52339719958/1 (the scheduled `runtime-pin-guard.yml` run
  on `c68d717d`, for `vendor:guard-pins`): `Coverage: lost (missing
  references 320, missing checks 0, fallen lane counts 0, malformed
  entries 0, runs not read 0)`. Every reference the gate change entry
  replaces is accounted for, its replacement found on both OSes in the
  pull-request and `main` runs. Of the 320, 8 are PR #358's own renames
  that the gate change entry does not list, 4 on each OS:
  `tests/integration/tasks/test_release.py`'s
  `TestPrereleasePrepare::test_asserts_the_staged_launchers_were_built_from_head`
  and `TestReleasePrepare::test_asserts_the_staged_launchers_were_built_from_head`,
  each renamed `test_verifies_the_staged_launchers_after_the_cross_compile`,
  and `tests/unit/tasks/test_build.py`'s
  `TestCompilingBuilds::test_each_cross_compile_prints_cargos_messages_through_a_pty[cli]`
  and `[server]`, split into
  `test_the_cli_cross_compile_builds_the_shipped_binaries_then_the_canary`
  and `test_the_server_cross_compile_prints_cargos_messages_through_a_pty`.
  The tool refuses them as ordinary renames at `d66ee540`, since that
  commit is a CI change, and asks for a gate change instead. With the
  8 added as replacements to a scratch copy of the gate change entry,
  the same runs report 312 missing references, none of them in this
  item's lane or renamed by PR #358, all dropped since the inventory's
  baseline commit `5682cc35`, and the run names none of them. This note
  first said all 312 were removed or renamed by ordinary commits.
  Corrected on 2026-12-29 (UTC), from PP-1095's research: 16 CI-change
  commits dropped 304 of them, 3 ordinary commits dropped 7, and 1, a
  `test:unit:frontend` name, is a misread in the CI log. No pull-request
  run of `main.yml` had started after the merge, so no run on a
  post-merge pull-request base is counted yet. On the user's decision of
  2026-12-28 (option A) the gate change entry now lists the 8 renames;
  re-run over the same three runs, the tool reports `Coverage: lost (missing references 312,
  missing checks 0, fallen lane counts 0, malformed entries 0, runs not
  read 0)`, and none of the 312 is in the release-guard lane or was
  removed or renamed by PR #358 (none was on `main` just before the merge
  and missing just after it). The criterion stays open, waiting on PP-1095.
  Settled on 2026-12-29 (UTC): `Coverage: holds`, in an item of its own
  below.
- Post-merge, the pull-request comparison (2026-12-29, UTC). It was run
  with `mise run measure:compare-ci -- --qualifying-only --os <os>
  --figure 'job:Run integration tests (<os>-latest)'` for each OS, read
  from the saved copies with no API requests for macOS:
  - Before side: the 12-run fresh baseline above, on the user's decision
    1 of 2026-12-29. PR #358's own run 52288254054 is left out.
  - After side: the 8 qualifying full-suite pull-request runs after the
    merge, as run/attempt (pull request): 52356925128/2 (#359),
    52357375576/4 (#360), 52378081926/4 (#361), 52395678104/2 (#362),
    52405734124/2 (#363), 52500706311/1 (#365), 52506185380/5 (#364)
    and 52533816980/1 (#366).
  - ubuntu, in the classes of `speed-calibration-ubuntu-2`:
    - fast: 7 before and 5 after, judged. `test-integration` went from
      340 s (308–557 s) to 260 s (231–397 s), an 80 s saving per run.
      That is inside the predicted 61.6 s to 95.6 s, so the falsifier
      does not fire. The after median is below the before side's
      maximum, so the job under test does not regress.
    - slow: 5 before and 2 after, too thin: 422 s to 315 s, not judged.
    - 52356925128/2's integration job (single-core 0.0862 s) falls
      between the classes.
  - macOS, one uncalibrated class, 12 before and 8 after, judged:
    787 s (533–1425 s) to 608 s (441–717 s), a 179 s saving per run.
    That is inside the predicted 10.6 s to about 258–262 s, so the
    falsifier does not fire. Leaving out 51610570646's cold-restore job,
    as the fresh baseline's medians do, gives 781 s to 608 s, 173 s.
  - Critical path, per after run, as `measure:ci-run` records it (job,
    probe-free seconds). A re-run attempt's path covers only that
    attempt's jobs.
    - 52356925128/2: macOS unit tests, 1613 s
    - 52357375576/4: macOS integration tests, 505 s
    - 52378081926/4: macOS E2E tests, 423 s
    - 52395678104/2: macOS E2E tests, 276 s
    - 52405734124/2: macOS unit tests, 1622 s
    - 52500706311/1: macOS unit tests, 1468 s
    - 52506185380/5: macOS unit tests, 1551 s
    - 52533816980/1: macOS unit tests, 1539 s
  - Median critical path, by the class of each run's ubuntu integration
    job:
    - fast: 1272 s before, ending at the macOS unit tests; 1539 s after,
      also ending at the macOS unit tests.
    - slow: 785 s before, ending at the macOS integration tests; 986.5 s
      over the 2 runs after, too thin.
    - every run, which is also macOS's one class: 1115.5 s before and
      1503.5 s after, each the mean of two runs ending at the macOS unit
      tests.

    The path rose with the macOS unit job's `test:unit:tasks` (below),
    not with the job under test. `test-integration` ends the path only
    in the re-run attempt 52357375576/4.
  - No job under test reaches the slowest required job outside them. In
    ubuntu's fast class `test-integration`'s after median, 260 s, is
    below `Run unit tests (ubuntu-latest)`'s 847 s. On macOS, 608 s is
    below `Run unit tests (macos-latest)`'s 1541 s. In every after run
    `Run unit tests (macos-latest)` (1455–1619 s) is longer than the
    longest job under test.
  - Test counts: the only fall is release-guard's 16 to 13 tests, which
    the Gate change entry `test:integration:release-guard` accounts for.
  - Task regressions, checked against test counts on the user's decision
    2 of 2026-12-29. The figures come from the regression analysis of
    2026-12-29, which read the saved logs, the runners' summary lines,
    per-test times from the `pytest -v` timestamps, and the tests
    collected at each merge on `main`. That analysis is not committed;
    this item carries its figures. `measure:compare-ci` reports each
    class's verdict as "rejected" on these task regressions, and each
    is judged below:
    - ubuntu `test:unit:tasks`, fast class: 698.86 s to 792.59 s, with
      11,980 tests before and 13,077 after, a median rise of 94 s. The
      summed per-test times rise by about 100 s, and split three ways.
      About 76 s is added tests. About 55 s of that is other pull
      requests' tests (#357 +281, #361 +64, #347 +31 and others), and
      about 21 s is #358's own +284 (see the shortfall below). About
      45 s is the existing `test_rust_cache_workflow.py` cases, made
      about 60% slower by #358's new rust-cache rules: the shortfall
      below. The other old tests got about 21 s faster. In the slow
      class the per-test time is flat (80.4 to 81.0 ms).
    - ubuntu and macOS `test:unit:design-automation`: 10.96 s to 41.52 s
      on ubuntu and 11.76 s to 52.19 s on macOS, with 118 tests before
      and 231 after. This is growth from #345, #350, #351 and #354, the
      daemon flake work. Their 36 new top-level tests wait in real time,
      62 s summed. Not a shortfall.
    - ubuntu and macOS `test:unit:frontend-licenses`: 21.65 s to
      25.36 s on ubuntu and 19.30 s to 23.03 s on macOS, with the same 4
      tests and the frontend unchanged. The cause is contention: the
      longer design-automation lane now spans its whole window. Each
      after median is inside its before range, 19.1–26.0 s on ubuntu
      and 13.2–37.2 s on macOS. Not a shortfall.
    - ubuntu `deps:install:docs-playwright`: 23.03 s to 25.90 s in the
      fast class, 21.17 s to 20.48 s in the slow. Every run makes the
      same downloads, so this is network variance. One after run fetched
      its apt packages at 515 kB/s and took 61.7 s. Not a shortfall.
    - macOS `test:unit:tasks`: 1240.4 s to 1468.9 s, with 12,336 tests
      before and 13,077 after. It carries the unit job from 1309 s to
      1541 s, above the before side's 1511 s maximum. About 100 s is
      added tests, about 30 s of them #358's own. About 101 s is old
      tests made slower:
      `test_rust_cache_workflow.py` +67 s (#358, the shortfall below)
      and `ci_experiment/test_vcs.py` +24 s (#357's measured-lane
      trailers). The rest is pooled-macOS variance.
    - macOS `test:integration:entrypoint`: 250.7 s to 323.1 s, with 79
      tests before and 118 after: +37 from #353 and +2 from #358. This
      is growth, and the per-test time fell 10%. Not a shortfall.
    - macOS `test:integration:hooks` (28.79 s to 50.36 s, 32 tests both
      sides), `test:integration:eval-fixtures` (34.9 s to 46.7 s, 193
      both) and `test:integration:design-automation` (104.2 s to
      120.3 s, 39 both). No commit in the window touches their tests or
      their subject code. The rise is a step inside the after side:
      hooks from #362 on, eval-fixtures from #363 on. #362 to #366
      change only records, state and agent instructions (`meta/`,
      `.accelerator/state/`, `.claude/skills/` and, in #365,
      `CLAUDE.md`). It
      shows in start-up before pytest as well as in pytest. The cause is
      runner and scheduling contention, and two of the slow after runs
      had the slowest macOS speed probes. Not shortfalls.
    - Not in the regression analysis, so checked against test counts
      here from the same saved logs. In each the test count is the same
      on both sides, every after median lies inside the before range,
      and every after value is at or below the before side's maximum:
      - macOS `test:e2e:visualiser`: 225.4 s to 255.6 s, 355 tests
      - macOS `test:integration:visualiser`: 210.3 s to 229.2 s, 146
        tests
      - macOS `test:unit:frontend`: 79.7 s to 86.7 s, 2,723 tests
      - macOS `build:frontend`: 35.8 s to 41.0 s, no tests

      The user decided on 2026-12-29 that these four are noise too
      (option A); no pull request in #359 to #366 touched them.
  - Shortfall, on the user's decision 2b of 2026-12-29: PR #358's own
    cost in `test:unit:tasks`, in two effects. The first is the slowdown
    of the existing rust-cache rule tests. Each of the 39 existing
    `test_each_fixture_reports_only_the_rule_it_breaks` cases got about
    1.2 s slower on ubuntu and 1.7 s slower on macOS. That is about
    +45 s per run in ubuntu's fast class and +67 s on macOS. Every case
    re-parses and re-walks every task module, and #358's rules added
    more of that work to each case. The second is #358's own 284 added
    tests, about 21 s per run in ubuntu's fast class and about 30 s on
    macOS, which the user decided on 2026-12-29 decision 2b covers too.
    The user declined the revert this shortfall calls for, because the
    net effect is a large saving: about 80 s per run in ubuntu's fast
    class and 179 s on macOS. PP-1106, "Parse each task module once in
    the rust-cache rule analysis", is the follow-up that speeds up both.
  - The merge-to-prerelease comparison was still open then, with 3 of
    its 8 runs. It is recorded in an item of its own below.
- Post-merge, `measure:check-coverage` again (2026-12-29, UTC), over the
  same three runs with no `--removed` or `--renamed`, once PP-1095 landed:
  `Coverage: holds`, with no missing reference or check, no fallen lane
  count, no malformed ledger entry and no run not read, and its 7 named
  commits all accepted, each recorded in its ledger record. The earlier claim that
  all 312 were removed or renamed by ordinary commits was wrong: a trace
  of every commit in `5682cc35..d66ee540` that touches an affected test
  file, collecting pytest ids at the commit and at its first parent,
  found that 16 CI-change commits dropped 304 of them, 3 ordinary commits
  dropped 7, and the one `test:unit:frontend` reference was misread from
  a log the runner damaged. The 304 are accounted for by the 16
  retrospective entries under Gate changes, the 7 by the 3 records under
  Ordinary removals and renames, and the frontend reference by the
  inventory's recorded misread identity; `--mapping` names each one's
  entry, record or run. Each entry and record was checked in a scratch
  workspace: its commit's first-parent diff touches a CI path (`.github/`,
  `tasks/` or the root `mise.toml`) for each entry and none for each
  record, its listed references equal the baseline references collected
  at its first parent but not at it, and every replacement, and every
  renamed reference's successor, is collected at `d66ee540`. No reference
  appears twice. Per commit, as CI path, then baseline references dropped
  and references listed (removed plus replaced or renamed):
  - `97e6d2869c70`: CI path; 4 and 4 (0 plus 4);
  - `c555f401140b`: CI path; 12 and 12 (6 plus 6);
  - `5129bdca62b4`: CI path; 4 and 4 (0 plus 4);
  - `e94535710672`: no CI path; 4 and 4 (0 plus 4 renamed);
  - `e09b9fdfae28`: CI path; 4 and 4 (0 plus 4);
  - `1a9b6e5a68dc`: CI path; 22 and 22 (10 plus 12);
  - `9d7fa9426531`: CI path; 2 and 2 (0 plus 2);
  - `8b0b6d6ddd99`: CI path; 8 and 8 (8 plus 0);
  - `7803472d8c21`: CI path; 10 and 10 (2 plus 8);
  - `e3b520d32a01`: CI path; 4 and 4 (4 plus 0);
  - `f62118f57738`: no CI path; 2 and 2 (0 plus 2 renamed);
  - `fbbaf691b962`: no CI path; 1 and 1 (0 plus 1 renamed);
  - `20ff4f86fc5d`: CI path; 160 and 160 (0 plus 160);
  - `546182dbed8f`: CI path; 6 and 6 (0 plus 6);
  - `08dbe9101818`: CI path; 4 and 4 (0 plus 4);
  - `4730306f4f71`: CI path; 44 and 44 (32 plus 12);
  - `a9691d30f6a8`: CI path; 2 and 2 (0 plus 2);
  - `cd9d0a6bf41b`: CI path; 6 and 6 (0 plus 6);
  - `7306b004f0d1`: CI path; 12 and 12 (0 plus 12).
- Post-merge, `measure:check-coverage` once more (2026-12-30, UTC),
  offline over the same three runs, on `main` at `2bd076d9`:
  `Coverage: holds`, exit 0.
- Post-merge, the merge-to-prerelease comparison (2026-12-30, UTC), over
  8 qualifying `main` runs each side. It is judged by working time, on
  the user's decision of 2026-12-30: the longest job the prerelease
  needs, from whichever attempt ran it, plus the "Create prerelease"
  job, without runner queue, release-lock wait or the runner speed
  probe. PP-1046 counts time the same way, as execution time without
  queue or lock wait, and so do the epic's targets; the item's words
  "elapsed time" left this open. No task prints the figure: it was added
  up from the `measure:ci-run` records. Seconds throughout; "tool path"
  is the record's critical path, which on a re-run counts only that
  attempt's jobs, and "from push" runs from the merge's push to the end
  of the prerelease job, queue and re-runs included.
  - Before, as prerelease: run/attempt, prerelease job, longest needed
    job, working time, tool path, from push:
    - `-pre.138`: 51498542558/4, 4329, 1846, 6175, 4672, 9916
    - `-pre.139`: 51522550007/2, 5878, 1594, 7472, 5959, 8554
    - `-pre.140`: 51679214501/7, 3144, 1235, 4379, 3144, 9855 (read by
      hand; the tool built no record, see below)
    - `-pre.141`: 51780245475/1, 1602, 1337, 2939, 2939, 3869
    - `-pre.142`: 51994626129/6, 1607, 1524, 3131, 1607, 8501
    - `-pre.143`: 52060325013/1, 2085, 1202, 3287, 3287, 3322
    - `-pre.144`: 52227536253/1, 3799, 1332, 5131, 5131, 5161
    - `-pre.145`: 52238986961/2, 2127, 1352, 3479, 2475, 14065
  - After, the same columns:
    - `-pre.146`: 52295065038/3, 2270, 1696, 3966, 3966, 7172
    - `-pre.147`: 52413245303/1, 2388, 1629, 4017, 4017, 4650
    - `-pre.148`: 52505697574/1, 2100, 1595, 3695, 3695, 4732
    - `-pre.149`: 52631415021/1, 2022, 1696, 3718, 3718, 8516
    - `-pre.150`: 52634316351/3, 1866, 1138, 3004, 2955, 20218
    - `-pre.151`: 52650085123/2, 2000, 1382, 3382, 2357, 16053
    - `-pre.152`: 52667541532/2, 1810, 1335, 3145, 3145, 10331
    - `-pre.154`: 52694712179/3, 2014, 1255, 3269, 2661, 8371
  - The longest needed job is the macOS unit tests in every run but
    three: the macOS integration tests in `-pre.138` and `-pre.139`, and
    the ubuntu unit tests in `-pre.150`.
  - The regression limit is a rise of 42 s in the median: the predicted
    change's upper bound, 40 s, plus 2 s.
  - **Judged: working time against the 6 runs after PR #335**
    (`-pre.140` to `-pre.145`), 3383 s to 3538.5 s, a rise of 155.5 s.
    This is **over the 42 s limit: a regression, recorded as a
    shortfall**. `-pre.138` and `-pre.139` were built with the thin LTO
    that #335 removed, so they are not like for like.
  - The other readings, recorded beside it and not judged:
    - working time against all 8 runs before: 3929 s to 3538.5 s, a
      fall of 390.5 s, which #335 flatters;
    - from push: 8527.5 s to 8443.5 s, a fall of 84 s, mostly queue and
      the wait between re-runs (against the 6 runs, 6831 s to 8443.5 s,
      a rise of 1612.5 s);
    - tool path: 3215.5 s to 3420 s, a rise of 204.5 s (against the 6
      runs, 3041.5 s to 3420 s, 378.5 s);
    - the record's wall time from the attempt's start: about 3791 s to
      5564 s, a rise of about 1773 s, queue and lock wait included.
  - By job, in medians against the 6 runs: the "Create prerelease" job
    itself fell by 88 s (2106 s to 2018 s), and its
    `prerelease:prepare` step, where this change adds its work, by
    131.5 s (1241 s to 1109.5 s). The macOS unit job rose by 154 s
    (1334.5 s to 1488.5 s).
  - Behind those medians, per run, the `prerelease:prepare` step and the
    macOS unit job:
    - before: `-pre.140` 2380, 1235; `-pre.141` 821, 1337; `-pre.142`
      850, 1524; `-pre.143` 1221, 1202; `-pre.144` 2925, 1332;
      `-pre.145` 1261, 1352
    - after: `-pre.146` 1121, 1696; `-pre.147` 1458, 1629; `-pre.148`
      1193, 1595; `-pre.149` 1040, 1696; `-pre.150` 966, 1089;
      `-pre.151` 1098, 1382; `-pre.152` 1060, 1335; `-pre.154` 1170,
      1255
  - Changes in medians do not add up. A fall of 88 s and a rise of 154 s
    make 66 s, not the judged 155.5 s, so neither job's change is a part
    of that figure.
  - One known cost is in the after side: PR #358's own cost in macOS's
    `test:unit:tasks`, about 97 s (about 67 s and 30 s), the shortfall
    recorded on 2026-12-29 whose revert the user had already declined.
    It comes from the pull-request comparison and was not measured again
    in these runs. It cannot be taken off the 154 s. PP-1106, its
    follow-up, merged in PR #374, so `-pre.152` and `-pre.154` already
    carry the fix. Split by the fix, against the same 6 runs before:
    - the 6 after runs without it: the macOS unit job's median is 1612 s,
      a rise of 277.5 s, and working time's is 3706.5 s, a rise of
      323.5 s;
    - the 2 after runs with it: 1335 s and 1255 s in the macOS unit job,
      against 1334.5 s before, and 3145 s and 3269 s of working time,
      against 3383 s before.
  - The samples are small: 6 runs, and 2. The macOS unit job ranges from
    1202 s to 1524 s before and from 1089 s to 1696 s over the 6 runs
    after, so these figures show why the split fails and measure nothing
    more. They do not show that PP-1106 removed the rise.
  - So the unexplained part of the rise is **not quantified**. No cause
    was looked for and none is claimed. The analysis of 2026-12-29 above
    names other contributors to macOS's `test:unit:tasks`, such as other
    pull requests' added tests and `ci_experiment/test_vcs.py`. They are
    possible here too, and were not measured in these runs.
  - This item first said that about 57 s was not explained, 154 s less
    97 s. The user was told that figure before deciding on 2026-12-30.
    Corrected on 2026-12-30 (UTC), from the review of PR #386. The judged
    figure and the verdict do not use it.
  - A revert is proposed, as the rule requires. The user declined it on
    2026-12-30, because it would lose a larger saving on every pull
    request.
  - `-pre.140` was read by hand. GitHub answered HTTP 502 to every
    request for the second page of its every-attempt job listing, which
    `measure:ci-run` needs, so the tool built no record. Its times come
    from attempt 7's own job listing. It is counted as qualifying: every
    job but the approval succeeded, and the logs of its macOS unit,
    integration, E2E, arm64 smoke and prerelease jobs each report 3
    CPUs.
  - `-pre.154` was made by attempt 3, after long runner queues, and
    counts. PP-1050 judges the attempt on its prerelease and every job
    that needs; all succeeded, on 3-CPU macOS runners, and
    `measure:ci-run` reports it as qualifying. Working time leaves the
    queue out and counts the jobs carried over from earlier attempts.
    `-pre.146`, counted since 2026-12-28, was an attempt 3 too.
  - `-pre.153` (run 52667552706/2, PR #372) does not count: its
    prerelease job, 163043618458, failed on a GitHub download error, and
    the release was published by hand with the user's approval.
  - In each of `-pre.149` to `-pre.152` and `-pre.154` the canary scan
    saw the marker on all four triples and both build-stamp checks
    passed. The same holds for the hand-published `-pre.153`: job
    163043618458's log shows all of them passing before the job failed in
    its "Finalise prerelease" step.
  - `measure:compare-ci --figure critical-path` over the 5 before runs it
    had copies of (`-pre.141` to `-pre.145`) and the 8 after prints
    "rejected". It applies the experiment's rule, not the 42 s limit, to
    the tool path, so it is a cross-check only.
- Post-merge, the success lines of the canary scan and the two
  build-stamp checks print with `flush=True`, so their timestamps in
  prereleases 2 and 3 are exact rather than lagging to the next cargo
  build's first line.

#### release-guard-canary-macos: replace release-guard's builds with a test-loopback canary on macOS

- **Loop or stage**: Stage 1, tuning what exists; the release-guard lane
  of `test-integration` ([3], PP-1022)
- **Hypothesis**: as `release-guard-canary-ubuntu`, on 3-CPU
  `macos-latest`, where the two release builds are 97% of the lane
  (96–98%, `e1-release-guard-macos-6`)
- **Predicted saving**: `job:release-guard-canary-macos /
  macos-latest`, macOS, per run, derived: 10.6 s to about 258–262 s,
  with J, the job saving without the lane, derived from
  `e1-release-guard-macos-6` (no macOS without-lane arm has run) and C
  taken as 3.6 s. The lower bound lies below the about 69 s the one
  class can judge. Derivation in `release-guard-canary-ubuntu`'s design
  note
- **Falsifier**: the measured saving, in this experiment or in the
  pull-request comparison, below 10.6 s in the one macOS class
- **Experiment slug**: `release-guard-canary-macos`
- **Base commit**: `35e6e833` (the merge of PR #349); the candidate is
  `8f439ddf`, as in `release-guard-canary-ubuntu`
- **Run IDs per arm** (3 CPUs, runner image `macos-26-arm64` version
  `20261215.0569.1` in every repetition; the baseline restored `main`'s
  `v0-rust-c261ba7c…-test-integration-Darwin-arm64-e4753c4d-a5b9007e`
  with a full match, the candidate restored the same entry by prefix
  for its key `…-e4753c4d-37727a99`; neither saved):
  - baseline: landed 52086355253 (rep 1), 52102754117 (rep 3),
    52106573399 (rep 5), 52109165623 (rep 6); failed 52111435318 (rep
    7); cancelled before a runner started them 52099153744 (rep 2) and
    52104638598 (rep 4)
  - candidate: landed 52104638545 (rep 4), 52106572898 (rep 5);
    cancelled before a runner started them 52097350389 (rep 1),
    52099154279 (rep 2), 52102754514 (rep 3), 52109166120 (rep 6) and
    52111435767 (rep 7)
- **Re-runs**: none
- **Decision**: stopped, not judged: baseline repetition 7 failed on a
  flake in the base's own `test:integration:entrypoint` (see the notes),
  which rules the slug out after 4 baseline and 2 candidate repetitions
  had landed, below the 5 per arm the one class needs.
  `measure:compare-ci` reports the class too thin
- **Speed classes**: one uncalibrated class (macOS on 3 CPUs), baseline
  4 landed runs and 1 failed, candidate 2 runs, too thin
- **Measured saving**: none judged. Indicative only: the landed
  baseline job times are 744–1080 s (median 781 s) and the candidate's
  550 and 591 s (median 570.5 s); release-guard's lane 636.75–950.56 s
  against 92.52 and 107.4 s
- **Pull request**: #358, approved by the user for merge on 2026-12-28
  (recorded in the design note) and merged at 12:28:43 UTC that day as
  `d66ee540`
- **Post-merge comparison**: none for this slug, which was ruled out;
  macOS's is recorded in `release-guard-canary-macos-3`
- **Status**: complete, without a verdict: superseded by
  `release-guard-canary-macos-3`. The design note is in
  `release-guard-canary-ubuntu`'s Notes, approved by the user on
  2026-12-27; the slug is ruled out by a failed repetition, and the user
  decided on 2026-12-27 to start a new slug (see the notes)

Notes:

- The design note for both OSes is in the Notes of
  `release-guard-canary-ubuntu`; its macOS items carry the
  confirmation re-run `e1-release-guard-macos-6`'s figures.
- The user's final approval of 2026-12-27 is that note's "Final
  approval" item, decisions 13 to 16: (b) on macOS too (decisions 13 and
  15), this iteration's derived prediction and falsifier (decision 14),
  and the experiment run now with the daemon flake fixed in parallel as
  `draft-adaz61` (decision 16).
- The user's approval of PR #358 for merge, of 2026-12-28, is that
  note's dated 2026-12-28 item, after the "Final approval" item.
- The experiment (Phase 6, pushed 2026-12-27 from 09:13 UTC with
  `mise run ci-experiment:push -- --slug release-guard-canary-macos
  --base 35e6e833… --candidate 8f439ddf… --job test-integration --os
  macos-latest`, no `--save-caches`): the harness pushed single
  repetitions, paired from rep 2. Real macOS jobs held it back for most
  of two hours, and seven repetitions were cancelled after waiting for
  a runner without one starting them, five of them candidate ones.
- The failure that ruled out the slug, baseline rep 7 (run
  52111435318, job 161135326512), is not the known design-automation
  daemon flake (`draft-adaz61`): `test:integration:design-automation`
  passed (`# fail 0`). `test:integration:entrypoint` failed one of 79
  tests on the base's own code:
  `tests/integration/entrypoint/test_accelerator_entrypoint.py::test_concurrent_cold_cache_slow_downloader_all_succeed`,
  six concurrent cold-cache bootstraps, one of which exited 1 with
  `accelerator: cannot create the launcher cache lock:
  …/root1/bin/.accelerator-lock-darwin-arm64`. In `bin/accelerator`'s
  `acquire_lock` that message follows a failed `mkdir` when the lock
  path is a link or exists as a non-directory, read by two separate
  tests (`[[ -e ]]`, then `[[ ! -d ]]`); a waiter that reclaims a dead
  owner's lock with `rmdir` between them would make an existing
  directory read as an unusable lock, which may explain it. It is
  unconfirmed and has no work item.
- The user's decision of 2026-12-27, after this slug was ruled out by
  baseline rep 7 (run 52111435318,
  `test_concurrent_cold_cache_slow_downloader_all_succeed`, "cannot
  create the launcher cache lock", in the base's own code): start a new
  slug now and fix the launcher cache-lock flake in parallel as its own
  item, the new slug keeping this one's base `35e6e833` and candidate
  `8f439ddf`.
- Third-party crates restore warm in the candidate's two landed
  repetitions: prefix-matched restore, no third-party crate compiled in
  any task, lane about 100 s.
- Coverage: as on ubuntu, `measure:check-coverage` lists the candidate
  runs apart; checked by hand, both landed candidate repetitions ran the
  13 release-guard tests, every macOS replacement the Gate change entry
  names among them and none of the references it replaces.

#### release-guard-canary-macos-2: replace release-guard's builds with a test-loopback canary on macOS, second slug

- **Loop or stage**: Stage 1, tuning what exists; the release-guard lane
  of `test-integration` ([3], PP-1022)
- **Hypothesis**: as `release-guard-canary-macos`
- **Predicted saving**: as `release-guard-canary-macos`: 10.6 s to
  about 258–262 s per run, derived
- **Falsifier**: as `release-guard-canary-macos`: the measured saving,
  in this experiment or in the pull-request comparison, below 10.6 s in
  the one macOS class
- **Experiment slug**: `release-guard-canary-macos-2`
- **Base commit**: `35e6e833` (the merge of PR #349); the candidate is
  `8f439ddf`, as in `release-guard-canary-macos`
- **Run IDs per arm** (3 CPUs, runner image `macos-26-arm64` version
  `20261215.0569.1` in both repetitions a runner started; the baseline
  restored `main`'s
  `v0-rust-c261ba7c…-test-integration-Darwin-arm64-e4753c4d-a5b9007e`
  with a full match; no candidate repetition started, so the
  candidate's restore was not observed; neither saved):
  - baseline: landed 52119069625 (rep 1); failed 52134378830 (rep 2)
  - candidate: cancelled before a runner started them 52119069707 (rep
    1) and 52134378633 (rep 2)
- **Re-runs**: none
- **Decision**: stopped, not judged: baseline repetition 2 failed on the
  design-automation daemon flake in the base's own
  `test:integration:design-automation` (see the notes), which rules the
  slug out after 1 baseline and no candidate repetition had landed
- **Speed classes**: one uncalibrated class (macOS on 3 CPUs), baseline
  1 landed run and 1 failed, candidate none, too thin
- **Measured saving**: none. The one landed baseline job took 713 s
- **Pull request**: #358, approved by the user for merge on 2026-12-28
  (recorded in the design note) and merged at 12:28:43 UTC that day as
  `d66ee540`
- **Post-merge comparison**: none for this slug, which was ruled out;
  macOS's is recorded in `release-guard-canary-macos-3`
- **Status**: complete, without a verdict: ruled out by a failed
  repetition and superseded by `release-guard-canary-macos-3`

Notes:

- Started on the user's decision of 2026-12-27 recorded in
  `release-guard-canary-macos`'s notes, pushed from 13:57 UTC with
  `mise run ci-experiment:push -- --slug release-guard-canary-macos-2
  --base 35e6e833… --candidate 8f439ddf… --job test-integration --os
  macos-latest`, no `--save-caches`, paired single repetitions. Network
  drops to `api.github.com` interrupted two pushes (exit 75), each
  resumed by the next.
- The failure, baseline rep 2 (run 52134378830, job 161208653022), is
  the flake decision 16 anticipated and `draft-adaz61` follows:
  `test:integration:design-automation` reported `# fail 0`,
  `# cancelled 2` and "expected at least 38 executed runtime cases, got
  37", its two cancelled tests both 30 s timeouts
  (`testTimeoutFailure`): "a click that navigates to an internal host
  is refused" (`daemon-runtime.test.js:357`) and "an operation that
  hangs past the backstop returns a complete envelope"
  (`test-run.js:400`). Every other task was still passing when the job
  stopped.

#### release-guard-canary-macos-3: replace release-guard's builds with a test-loopback canary on macOS, on a base carrying both flake fixes and the re-run rule

- **Loop or stage**: Stage 1, tuning what exists; the release-guard lane
  of `test-integration` ([3], PP-1022)
- **Hypothesis**: as `release-guard-canary-macos`
- **Predicted saving**: as `release-guard-canary-macos`: 10.6 s to
  about 258–262 s per run, derived
- **Falsifier**: as `release-guard-canary-macos`: the measured saving,
  in this experiment or in the pull-request comparison, below 10.6 s in
  the one macOS class
- **Experiment slug**: `release-guard-canary-macos-3`
- **Base commit**: `93db87e0` (the merge of PR #357, PP-1083, after
  PRs #353 and #354 fixed the launcher cache-lock and design-automation
  daemon flakes); the candidate is `9d239782`, the gate change rebased
  onto it with `tasks/ci_experiment/` restored to the base's, as D27 of
  the PP-1022 plan built `8f439ddf`
- **Run IDs per arm** (the runs that count as `ci-experiment:runs`
  lists them; 3 CPUs, runner image `macos-26-arm64` version
  `20261215.0569.1` in every repetition; the baseline restored `main`'s
  `v0-rust-e78c25f7…-test-integration-Darwin-arm64-e4753c4d-1f5e0374`
  with a full match, the candidate restored the same entry by prefix
  for its key `…-e4753c4d-656efacd`; neither saved):
  - baseline: 52243407767 (rep 1), 52247534781 (rep 2), 52249645980
    (rep 3), 52255725934 (rep 5), 52258427642 (rep 6)
  - candidate: 52246066553 (rep 1), 52247534436 (rep 2), 52249646580
    (rep 3), 52253172397 (rep 4), 52261199274 (rep 7)
- **Re-runs**: none; no repetition failed, so none was set aside
- **Decision**: accepted in the one class, on the user's decision of
  2026-12-28 (option A) that the three task regressions are runner-speed
  noise: they concentrate in candidate reps 2 and 4, which ran on the
  slowest runners of either arm by the speed probe; macOS has no
  calibrated speed classes to separate them; and none of the three lanes
  runs code the gate change touches. On
  `job:release-guard-canary-macos-3 / macos-latest` the candidate's
  median, 534 s, lies below the baseline's minimum, 673 s, with no
  failing task. `measure:compare-ci`'s verdict is "rejected" through
  two guards: the test-count guard, release-guard's 16 tests against
  13, which the Gate change entry `test:integration:release-guard`
  accounts for as on ubuntu; and three task regressions in lanes the
  gate change does not touch, each a candidate median more than 5% and
  2 s above the baseline's: `test:integration:design-automation`
  74.52 → 105.68 s, `test:integration:hooks` 24.5 → 45.75 s and
  `test:integration:eval-fixtures` 34.4 → 39.49 s (see the notes)
- **Speed classes**: one uncalibrated class (macOS on 3 CPUs),
  baseline 5 and candidate 5 runs, judged (accepted on the user's
  decision of 2026-12-28, as above)
- **Measured saving**: 193 s per run, the job's median falling from
  727 s to 534 s (−27%), inside the predicted 10.6 s to about 258–262 s
  and above 10.6 s, so the falsifier does not fire. Release-guard's
  lane fell from a median 633.14 s (561.82–659.54) to 83.65 s
  (68.56–148.34)
- **Pull request**: #358, approved by the user for merge on 2026-12-28
  (recorded in the design note) and merged at 12:28:43 UTC that day as
  `d66ee540`
- **Post-merge comparison**: the pull-request comparison is recorded
  (2026-12-29) in `release-guard-canary-ubuntu`'s notes, with macOS's
  other post-merge evidence: its named run, the three post-merge
  prereleases and the 22 s falsifier verdict. The one macOS class is
  judged: 787 s to 608 s, a 179 s saving inside the predicted 10.6 s to
  about 258–262 s, so the falsifier does not fire. It has one
  shortfall, PR #358's own cost in `test:unit:tasks`: the slower
  existing rust-cache rule tests, about +67 s, and its 284 added tests,
  about +30 s. The user declined its revert on 2026-12-29. The
  merge-to-prerelease comparison is recorded (2026-12-30) in the same
  notes and has a shortfall too: median working time rose by 155.5 s,
  over the 42 s limit, and how much of it is unexplained is not
  quantified. The user declined its revert on 2026-12-30
- **Status**: complete, with two shortfalls whose reverts the user
  declined. The experiment's verdict is recorded, with the
  user's decision of 2026-12-28 on the three task regressions, and so is
  the pull-request comparison, with the user's decisions of 2026-12-29
  (notes below). The pull request is Phase 7 of the PP-1022 plan

Notes:

- Started on the user's decisions of 2026-12-27 and 2026-12-28 (D29 of
  the PP-1022 plan): fix both macOS flakes, then one new macOS slug on a
  fresh base under PP-1083's re-run rule. Pushed from 06:55 UTC on
  2026-12-28 with `mise run ci-experiment:push -- --slug
  release-guard-canary-macos-3 --base 93db87e0… --candidate 9d239782…
  --job test-integration --os macos-latest --measured-lane
  test:integration:release-guard`, no `--save-caches`, one push
  invocation to the target (09:06 UTC): alternating single repetitions
  at first, paired from rep 2.
- The one measured lane is `test:integration:release-guard`, the lane
  the saving, prediction and falsifier rest on (D30 of the PP-1022
  plan); a baseline test failure in any other lane could have been set
  aside and re-run once. None was needed.
- Three repetitions were cancelled after waiting 15 minutes for a
  runner without one starting them: baseline rep 4 (run 52253171606)
  and candidate reps 5 (52255725963) and 6 (52258427635). The harness
  owed each again; they are retries, not failures.
- Every repetition job ran its tests as `mise run --continue-on-error
  test:integration` (for example run 52243407767's log at 07:02:45 UTC),
  the step PP-1083 introduced.
- Third-party crates restore warm in every candidate repetition: the
  prefix-matched restore compiled no third-party crate in any task, as
  in the baseline's full-match restore (`measure:compare-ci` reports
  every `crates:` figure 0 in both arms).
- The three task regressions sit in small lanes the gate change does
  not touch and are spread across the candidate's runs:
  design-automation 52.17–135.22 s against 60.67–113.75 s, hooks
  17.58–57.72 s against 17.98–28.9 s, eval-fixtures 23.72–72.92 s
  against 31.89–38.28 s. The candidate's slowest jobs, rep 2 (699 s)
  and rep 4 (747 s), ran on the slowest runners of either arm by the
  speed probe's all-core figure (1.1232 s and 0.9153 s, against
  0.7616–0.8555 s for the baseline), and between them hold each of the three
  lanes' largest candidate time. Without release-guard's two release
  builds the other lanes share the 3 CPUs with each other rather than
  with the builds, which may move where these lanes land in the
  schedule; that is unconfirmed.
- Coverage: as on ubuntu, checked by hand from each candidate
  repetition's `measure:ci-run` record: all 5 ran the 13 release-guard
  tests, both macOS replacements the Gate change entry names among them
  (`test_a_release_canary_built_with_test_loopback_is_rejected` and
  `test_a_default_release_canary_passes_the_loopback_guard`) and none of
  the references it replaces; every baseline repetition ran the 16.
- 2026-12-29 (UTC): the user decided the pull-request comparison's
  before side (decision 1, option B): the 12-run fresh baseline, with
  PR #358's own run 52288254054 left out. The user signed off on the
  result: "the change clearly produces an improvement".
- 2026-12-29 (UTC): the user decided that each regressed task is
  checked against its test counts (decision 2, option C), from the
  regression analysis of 2026-12-29. A rise explained by other pull
  requests' test growth is not a shortfall. Nor is one explained by
  contention or noise, as in macOS's `test:integration:hooks`,
  `test:integration:eval-fixtures` and
  `test:integration:design-automation`. Each task's cause is in
  `release-guard-canary-ubuntu`'s "Post-merge, the pull-request
  comparison" item.
- 2026-12-29 (UTC): the user decided that PR #358's own slowdown of the
  existing rust-cache rule tests in macOS's `test:unit:tasks`, about
  +67 s, is a shortfall (decision 2b, option A). The user declined the
  revert, because the net effect is a large saving: about 179 s per run
  on macOS and 80 s in ubuntu's fast class. Follow-up items for the
  unit-test optimisations are being raised.
- 2026-12-29 (UTC): the user decided that four flagged macOS tasks the
  regression analysis does not cover are noise (option A):
  `test:e2e:visualiser`, `test:integration:visualiser`,
  `test:unit:frontend` and `build:frontend`. Each has the same test
  count on both sides, every after median lies inside the before range,
  and no pull request in #359 to #366 touched them.
- 2026-12-29 (UTC): the user decided that #358's own 284 added tests,
  about 30 s per run on macOS and 21 s in ubuntu's fast class in
  `test:unit:tasks`, are covered by decision 2b too (option A): a
  shortfall caused by #358, with the revert declined because of the net
  saving. The shortfall is #358's two effects, the slower existing
  rust-cache rule tests and the new tests. PP-1106, "Parse each task
  module once in the rust-cache rule analysis", is the follow-up that
  speeds up both.

#### unit-tasks-xdist-2-ubuntu: run test:unit:tasks across two pytest-xdist workers on ubuntu

- **Loop or stage**: Stage 1, tuning what exists; PP-1041's
  `test:unit:tasks` slice (PP-1108)
- **Hypothesis**: running `test:unit:tasks` across 2 xdist workers divides
  its serial time across the runner's CPUs, which it now leaves idle for
  most of the job once the shorter lanes finish, so the `Run unit tests`
  job, whose wall the lane sets, finishes sooner
- **Predicted saving**: `job:unit-tasks-xdist-2-ubuntu / ubuntu-latest`,
  per run: fast class 40 s to 95 s, and at least 25 s; slow class 45 s to
  120 s, and at least 30 s. Read again at the base, after the
  temporary-folder fix (#413) and before the first push. Derivation in the
  notes
- **Falsifier**: in any judged class, the candidate's job median is not
  below the baseline's minimum (within noise or rejected), or the measured
  job saving is below that class's lower bound (fast 25 s, slow 30 s), or
  any task figure regresses under the decision rule (more than 5% and more
  than 2 s), or any lane's test count falls, or any candidate task fails. A
  rejection from slower sibling lanes of the same job alone counts as
  accepted when the job's median falls by more than the sum of the
  siblings' slowdowns and no task fails; otherwise the user decides. The
  sum is of each regressed sibling's rise in median, in the class judged
- **Experiment slug**: `unit-tasks-xdist-2-ubuntu`, never pushed; see the
  first note
- **Base commit**: `241ad04efa6b4dc15ec2cd218a14b11ed4259ab5`, the merge of
  the temporary-folder fix (#413)
- **Run IDs per arm**: ordinary runs, one job each
  - baseline: 53048916729, 53053643987, 53055384241, 53057749249,
    53060002326
  - candidate: 53055983605, 53058630730, 53060860320
- **Re-runs**: none
- **Decision**: rejected by hand, without a verdict of the CI timing tool. No
  gain is shown, and the falsifier is met in the fast class. The lane stays
  serial. The coordinator decided this on 2027-01-01, under the user's decision
  of 31 December to do what is needed to get the runtime down
- **Speed classes**: fast, 3 baseline and 3 candidate jobs; slow, 2 and 0. Both
  are too thin to judge
- **Measured saving**: fast class, medians: 8 s (536 s to 528 s), against a
  lower bound of 25 s
- **Pull request**: none merged the change. #414 takes the two workers out
  again and keeps the test fixes and these records
- **Post-merge comparison**: not merged
- **Status**: complete

Notes. The first was written on 2026-12-31 after the first reading with two
workers, the rest before any reading:

- **Judged from ordinary runs, not from an experiment.** Real macOS runs held
  the experiment queue and nothing was pushed. The pull request's own `Run
  unit tests` jobs are the candidate readings. The baseline began as the three
  runs that hold #413 and run the lane serially: 53048916729 (543 s, fast),
  53053643987 (719 s, slow) and 53055384241 (517 s, fast). Two runs of main
  came later: 53057749249 (536 s, fast) and 53060002326 (743 s, slow).
- **What stopped the push**, added on 2027-01-01. The harness refuses while a
  real macOS job is queued or running, and from 23:12 UTC that was so all but
  about three minutes. The one attempt with a kept log fell into that gap, at
  23:46 UTC. The budget refused it: another experiment was in flight, so it
  would have made 3 runs of at most 2, and 6 jobs of at most 5.
- The rule for ubuntu, set after the first reading (541 s): no reading shows a
  loss beyond noise. That is weaker than the falsifier above, which asks for a
  saving. A gain is claimed only if the readings show one.
- These readings are not paired. They ran at other times, on other machines
  and beside other jobs, and are too few for `measure:compare-ci`.

- The temporary-folder fix (#413) removed the scan that made each test of the
  lane cost more than the one before it. Before it this entry predicted 315 s
  to 385 s in the fast class and 460 s to 560 s in the slow one. Those
  figures no longer hold and were replaced before any push.
- CI figures the prediction rests on: the only two passing `Run unit tests
  (ubuntu-latest)` jobs that hold the fix, both serial. Seconds:

  | Figure | Fast class, run 53048916729 | Slow class, run 53053643987 |
  | --- | --- | --- |
  | Job | 543 | 719 |
  | `test:unit:tasks` | 482 | 645 |
  | `test:unit:cli` | 316 | 411 |
  | `test:unit:frontend` | 55 | 87 |
  | Chain of the last two | 371 | 498 |
  | `test:unit:visualiser` | 61 | 89 |
  | `test:unit:design-automation` | 27 | 28 |

  One job a class is thin. In the 12 jobs of 31 December from before the fix
  the job's time spread by about 9% in the fast class and 17% in the slow
  one.
- Derivation. The job ends with the later of the lane and the
  `test:unit:cli` then `test:unit:frontend` chain, plus 61 s and 74 s
  outside both. Two workers bring the lane to 0.55 to 0.68 of its serial
  time: 265 s to 330 s in the fast class, 355 s to 440 s in the slow one.
  The chain rises by 5% to 20% under them, to 390 s to 445 s and 525 s to
  600 s. So the chain and no longer the lane ends the job, at 450 s to 505 s
  and at 600 s to 675 s.
- The most two workers can save is the lead of the lane over the chain, 111 s
  and 147 s, less what they slow the chain by.
- The lower bounds are about 4% of the job's time. Below them the gain is not
  worth a lane that no longer runs its tests in order.
- The chain's predicted rise is itself more than 5% and 2 s, so
  `measure:compare-ci` may print "rejected" for the sibling lanes alone.
  The rule in the falsifier then applies.
- Tests a run, on ubuntu: 15,494 passed and 36 skipped at the base. The
  baseline's own count is what the guard uses.
- Local figures from before the fix, at `4cef419a` on a 16-core Mac on
  2026-12-31. They show
  that the change works and that no outcome moves, and say nothing about the
  runners. Each was run once, and pytest's own time is given:

  | Run | Lane | Whole command | Load before and after |
  | --- | --- | --- | --- |
  | serial, alone | 712 s | 725 s | 7.7, 5.4 |
  | `-n 2`, alone | 318 s | 319 s | 5.4, 8.6 |
  | serial, in `mise run test:unit` | 1,156 s | 1,160 s | 5.5, 10.3 |
  | `-n 2`, in `mise run test:unit` | 425 s | 428 s | 7.4, 10.2 |

  Other heavy work ran beside the serial roll-up for 17 of its 19 minutes
  (load 32 on average), so that row is too slow and the two roll-ups are not
  compared. It also ran for the last minute of `-n 2` alone.
- `-n 2` alone took less than half the serial time. That fits the
  temporary-folder scan: each worker has a base folder of its own, with half
  the directories. The fix takes that part of the gain away: with it, the
  serial lane took 319 s and `-n 2` 328 s on the same Mac, once each while it
  was busy.
- All four runs name the same 15,523 tests with the same outcomes: 15,522
  passed and 1 skipped, which cannot install uv over the network.
- Collection of 15,523 tests took 4 s. The first worker ended 4 s before the
  last alone, and 3 s before it in the roll-up.
- Push command, from the commit that holds the candidate and this entry:
  `mise run ci-experiment:push -- --slug unit-tasks-xdist-2-ubuntu --base
  <base> --candidate <n2-commit> --job test-unit --os ubuntu-latest
  --measured-lane test:unit:tasks`.
- Runs expected: 5 landed repetitions per arm in one speed class, at most
  15 per arm, against the limit of 60 experiment runs a day. Ubuntu is
  pushed and judged before macOS.
- The count is judged against this job's lane mix at the base, so a later
  change to the job's lanes judges it again.
- Readings, added on 2027-01-01 after the last one. Seconds; the probe is the
  all-core part of the runner speed line, where less is faster:

  | Run | Workers | Job | Lane | cli | Chain | Single-core | Probe |
  | --- | --- | --- | --- | --- | --- | --- | --- |
  | 53048916729 | 1 | 543 | 482 | 316 | 371 | 0.056 | 0.63 |
  | 53055384241 | 1 | 517 | 438 | 286 | 341 | 0.071 | 0.72 |
  | 53057749249 | 1 | 536 | 465 | 293 | 343 | 0.056 | 0.60 |
  | 53053643987 | 1 | 719 | 645 | 411 | 498 | 0.091 | 1.04 |
  | 53060002326 | 1 | 743 | 674 | 434 | 522 | 0.094 | 1.03 |
  | 53055983605 | 2 | 541 | 447 | 418 | 474 | 0.072 | 0.81 |
  | 53058630730 | 2 | 528 | 421 | 402 | 455 | 0.070 | 0.79 |
  | 53060860320 | 2 | 444 | 337 | 335 | 378 | 0.070 | 0.74 |

- Only run 53055384241 has a serial job of a speed like the three with two
  workers: 517 s against 541 s, 528 s and 444 s. Two are slower and one is
  faster, so nothing is shown either way.
- Two workers make the lane a little shorter and `test:unit:cli` longer. The
  chain then ends the job, as predicted, but it rises by more than the 20%
  allowed for: 341 s to a median of 455 s on runners of like speed.
- **Where the gain came from.** #413 gave what PP-1108 looked for. Over the three
  runs of main before and after it, the job's median fell from 1,282 s to 719 s
  on ubuntu and from 1,789 s to 1,013 s on macOS. PP-1141 holds those runs.

#### unit-tasks-xdist-2-macos: run test:unit:tasks across two pytest-xdist workers on macOS

- **Loop or stage**: Stage 1, tuning what exists; PP-1041's
  `test:unit:tasks` slice (PP-1108)
- **Hypothesis**: as `unit-tasks-xdist-2-ubuntu`
- **Predicted saving**: `job:unit-tasks-xdist-2-macos / macos-latest`, in
  the one uncalibrated class on 3 CPUs, per run: between a loss of 65 s
  and a saving of 70 s, so perhaps none. Read again at the base, after the
  temporary-folder fix (#413) and before the first push. Derivation in the
  notes
- **Falsifier**: as `unit-tasks-xdist-2-ubuntu`, in the one macOS class,
  with a lower bound of 0 s: a job median that does not fall refutes the
  hypothesis on macOS. Three repetitions per arm are judged by hand,
  as the notes say, not by `measure:compare-ci`
- **Experiment slug**: `unit-tasks-xdist-2-macos`, never pushed; see the
  first note
- **Base commit**: `241ad04efa6b4dc15ec2cd218a14b11ed4259ab5`, as
  `unit-tasks-xdist-2-ubuntu`
- **Run IDs per arm**: ordinary runs, one job each
  - baseline: 53048916729, 53055384241, 53053643987, 53060002326,
    53057749249
  - candidate: 53060860320, attempts 1, 2 and 3
- **Re-runs**: attempts 2 and 3 re-ran this job alone, to reach three
  readings on 3 CPUs. Two more jobs do not count; see the notes
- **Decision**: rejected by hand, without a verdict of the CI timing tool. The
  rule is not met: two of the three readings are above 801 s. The lane stays
  serial, decided as for `unit-tasks-xdist-2-ubuntu`
- **Speed classes**: one uncalibrated class, 5 baseline and 3 candidate jobs
- **Measured saving**: medians: 99 s (1,004 s to 905 s), not proved; see the
  notes. Against the first three baseline jobs alone it was 89 s (994 s)
- **Pull request**: none merged the change, as for `unit-tasks-xdist-2-ubuntu`
- **Post-merge comparison**: not merged
- **Status**: complete

Notes. The first was written on 2026-12-31 after the first reading with two
workers, the rest before any reading:

- **Judged from ordinary runs, not from an experiment**, as
  `unit-tasks-xdist-2-ubuntu`'s notes say. The rule is still three candidate
  readings, none with a failed unit test and each faster than the fastest
  baseline run. The baseline is the three runs that hold #413 and run the
  lane serially: 53048916729 (801 s), 53055384241 (994 s) and 53053643987
  (1,004 s). So each reading must be below 801 s. The first reading, 461 s,
  was known when the baseline was chosen. Two serial runs of main came later,
  53060002326 (1,013 s) and 53057749249 (1,055 s). They do not move the rule.

- Before the temporary-folder fix (#413) this entry predicted 580 s to 790 s.
  That no longer holds and was replaced before any push.
- CI figures the prediction rests on: the only two passing `Run unit tests
  (macos-latest)` jobs that hold the fix, both serial. Seconds:

  | Figure | Run 53048916729 | Run 53053643987 | Mean |
  | --- | --- | --- | --- |
  | Job | 801 | 1,004 | 903 |
  | `test:unit:tasks` | 707 | 898 | 802 |
  | `test:unit:cli` | 519 | 687 | 603 |
  | `test:unit:frontend` | 57 | 73 | 65 |
  | Chain of the last two | 576 | 760 | 668 |
  | `test:unit:visualiser` | 123 | 180 | 151 |
  | `test:unit:design-automation` | 29 | 29 | 29 |

- Derivation, from the means. `test:unit:cli` fills the 3 CPUs for most of
  the job, so a second worker mostly takes CPU from it. Two workers bring the
  lane to 0.6 to 0.75 of its serial time, 480 s to 600 s. The chain rises by
  10% to 30%, to 735 s to 870 s, and ends the job. With the 100 s outside
  both, the job ends at 835 s to 970 s, against 903 s.
- The two serial jobs differ by 203 s. A change this small can stay hidden
  behind that, so three candidate repetitions may well not each beat the
  fastest baseline. If macOS gains nothing, or loses, the user decides
  whether it runs two workers.
- The chain's predicted rise may print "rejected" for the sibling lanes
  alone, as on ubuntu.
- Tests a run, on macOS: 15,527 passed and 3 skipped at the base.
- The local figures are in `unit-tasks-xdist-2-ubuntu`'s notes.
- Push command, in the background with its output outside the repository:
  `mise run ci-experiment:push -- --slug unit-tasks-xdist-2-macos --base
  <base> --candidate <n2-commit> --job test-unit --os macos-latest
  --measured-lane test:unit:tasks --repetitions 3`. It is pushed only if
  ubuntu accepts the change.
- Runs expected: 6, 3 landed repetitions per arm, each its own run, one
  macOS job at a time. The user decided on 2026-12-31 that 3 candidate
  repetitions are enough to raise and merge the change, if none fails a test
  and each is faster than the fastest baseline repetition at the same base.
  The comparison after the merge gives the full macOS figure, and a
  regression is reverted.
- Readings on 3 CPUs, added on 2027-01-01 after the last one. Columns as in
  `unit-tasks-xdist-2-ubuntu`'s notes:

  | Run | Workers | Job | Lane | cli | Chain | Single-core | Probe |
  | --- | --- | --- | --- | --- | --- | --- | --- |
  | 53048916729 | 1 | 801 | 707 | 519 | 576 | 0.127 | 0.80 |
  | 53055384241 | 1 | 994 | 891 | 653 | 743 | 0.119 | 0.90 |
  | 53053643987 | 1 | 1,004 | 898 | 687 | 760 | 0.117 | 0.85 |
  | 53060002326 | 1 | 1,013 | 899 | 642 | 726 | 0.131 | 0.80 |
  | 53057749249 | 1 | 1,055 | 941 | 685 | 770 | 0.123 | 0.85 |
  | 53060860320, attempt 1 | 2 | 703 | 509 | 562 | 614 | 0.106 | 0.60 |
  | 53060860320, attempt 2 | 2 | 905 | 667 | 718 | 801 | 0.114 | 0.67 |
  | 53060860320, attempt 3 | 2 | 907 | 682 | 736 | 807 | 0.127 | 0.67 |

- **The gain is not proved.** All three machines with two workers did the
  all-core part of the speed probe faster than all five serial ones, by
  about a fifth. That alone may explain 99 s. Only a paired experiment can
  tell the two apart.
- Two jobs do not count. Run 53055983605 took 461 s, but on a machine with 5
  CPUs. Run 53058630730, on 3 CPUs, failed a test of this lane. Its job
  stopped at 940 s, when `test:unit:cli` had run about half of its tests.
- That test, `test_a_refusal_ends_a_worker_that_did_not_start_the_hook_itself`,
  ended the hook's process group as soon as the hook had killed its parent,
  sometimes before the hook's second kill. The race is in the serial lane too;
  a busy machine makes it likely. A delay of 1 s in the hook shows it every
  time. The test now waits for the second kill and asserts the same.
- Every reading ran the tests of the base, by the same names, with the same
  ones skipped, plus the four that the change adds. From the second
  run on, one case of `test_keeper.py` had another name. That was undone.
- `measure:check-coverage` over run 53060860320 and two runs of main finds no
  fallen lane count. It lists 11 tests of this lane per system and 3 checks as
  missing. Each of the tests is missing from main's own runs too.
- The first worker ended 35 s to 51 s before the last on macOS, and 12 s on
  ubuntu.

#### own-job-tasks-ubuntu: run `test:unit:tasks` in a unit job of its own on ubuntu, first slug

- **Loop or stage**: Stage 2, restructuring jobs, builds and caches; a
  measurement for the user's decision (PP-1149)
- **Hypothesis**: `test:unit:tasks` ends the job because it shares the processors
  with six other lanes. In a job of its own it ends sooner
- **Predicted saving**: today's job takes 560 s to 660 s, this job 400 s to 520 s
- **Falsifier**: the median of this job is not below the median of today's job
- **Experiment slug**: `own-job-tasks-ubuntu`
- **Base commit**: `002ccfc3` (the merge of PR #423)
- **Run IDs per arm**:
  - baseline: none
  - candidate: none landed; 53201949644 failed and 53174337120 was rejected by its gate
- **Re-runs**: none
- **Decision**: ruled out by three failed repetitions; begun again as
  `own-job2-tasks-ubuntu`
- **Speed classes**: none
- **Measured saving**: none
- **Pull request**: none; `main.yml` stays as it is
- **Post-merge comparison**: not merged
- **Status**: complete

Notes:

- All three repetitions failed one test of 15,804,
  `test_no_workflow_reaches_a_ci_timing_task[ci-experiment.yml]`. Its reader
  takes the option in `mise run --continue-on-error test:unit` for a task. The
  harness writes that option into every arm, so no experiment that runs this
  lane can pass until the reader on `main` skips options.
- Their tests took 232, 310 and 333 s, for information only.

#### own-job2-tasks-ubuntu: run `test:unit:tasks` in a unit job of its own on ubuntu

- **Loop or stage**: Stage 2, restructuring jobs, builds and caches; a
  measurement for the user's decision (PP-1149)
- **Hypothesis**: `test:unit:tasks` ends the job because it shares the processors
  with six other lanes. In a job of its own it ends sooner
- **Predicted saving**: today's job takes 560 s to 660 s, this job 400 s to 520 s
- **Falsifier**: the median of this job is not below the median of today's job
- **Experiment slug**: `own-job2-tasks-ubuntu`
- **Base commit**: `002ccfc3` (the merge of PR #423)
- **Run IDs per arm**:
  - baseline: 53209548733, of the slug `own-job2-today-ubuntu`
  - candidate: 53205530874
- **Re-runs**: none
- **Decision**: a measurement only. PP-1149 recommends not to split: with all macOS
  jobs back on pull requests, the gain on "CI passed" is below the 120 s fixed
  before the trial
- **Speed classes**: not judged; three repetitions per job
- **Measured saving**: today's job 672 s at the median (617 to 685), this job 384 s
  (302 to 414)
- **Pull request**: none; `main.yml` stays as it is
- **Post-merge comparison**: not merged
- **Status**: complete

Notes:

- The predictions and falsifiers of the four `own-job2` entries were written on
  2027-01-01 before the first push, for the slugs `own-job-*`.
- The harness repeats one job per experiment, and every job needed the
  correction of the reader. So each of the three jobs is a candidate arm of its
  own slug: `own-job2-today-*`, `own-job2-tasks-*` and `own-job2-others-*`.
  The baseline named here is today's job with that correction.
- The split jobs add `MISE_TASK_SKIP` to the environment of the step that runs
  `mise run test:unit`, so mise leaves out the other lanes and what only they
  need. Set-up and caches are those of today's job. All 19 jobs restored both
  caches, with a full match of the cargo cache, and none saved one.
- A step that names the lane itself fails nine tests of this lane. PP-1149 says
  what a real split has to change in the guards.
- `measure:compare-ci` cannot compare jobs of different slugs, and wants five
  repetitions in a class. The times are from the GitHub API and the processor
  counts and test names from the logs, read by a script outside the repository.
- Both sides ran the same tests by name: 28,614 on ubuntu, 28,643 on macOS.

#### own-job2-others-ubuntu: run the other six unit lanes without `test:unit:tasks` on ubuntu

- **Loop or stage**: Stage 2, restructuring jobs, builds and caches; a
  measurement for the user's decision (PP-1149)
- **Hypothesis**: the other six lanes end sooner when `test:unit:tasks` does not
  share their processors
- **Predicted saving**: today's job takes 560 s to 660 s, this job 380 s to 500 s
- **Falsifier**: the median of this job is not below the median of today's job
- **Experiment slug**: `own-job2-others-ubuntu`
- **Base commit**: `002ccfc3` (the merge of PR #423)
- **Run IDs per arm**:
  - baseline: 53209548733, of the slug `own-job2-today-ubuntu`
  - candidate: 53213031861
- **Re-runs**: none
- **Decision**: a measurement only. PP-1149 recommends not to split: with all macOS
  jobs back on pull requests, the gain on "CI passed" is below the 120 s fixed
  before the trial
- **Speed classes**: not judged; three repetitions per job
- **Measured saving**: today's job 672 s at the median (617 to 685), this job 486 s
  (436 to 491)
- **Pull request**: none; `main.yml` stays as it is
- **Post-merge comparison**: not merged
- **Status**: complete

Notes: the method is in `own-job2-tasks-ubuntu`'s notes.

#### own-job2-tasks-macos: run `test:unit:tasks` in a unit job of its own on macOS

- **Loop or stage**: Stage 2, restructuring jobs, builds and caches; a
  measurement for the user's decision (PP-1149)
- **Hypothesis**: `test:unit:tasks` ends the job because it shares the processors
  with six other lanes. In a job of its own it ends sooner
- **Predicted saving**: today's job takes 900 s to 1,050 s; the longer of this job and
  `own-job2-others-macos` takes 660 s to 780 s
- **Falsifier**: the longer of the two medians is not at least 120 s below the
  median of today's job
- **Experiment slug**: `own-job2-tasks-macos`
- **Base commit**: `002ccfc3` (the merge of PR #423)
- **Run IDs per arm**:
  - baseline: 53205297703, 53214681992 and 53221822701, of the slug
    `own-job2-today-macos`
  - candidate: 53207445436, 53212532971, 53219147812
- **Re-runs**: none
- **Decision**: a measurement only. PP-1149 recommends not to split: with all macOS
  jobs back on pull requests, the gain on "CI passed" is below the 120 s fixed
  before the trial
- **Speed classes**: not judged; three repetitions per job, macOS is not calibrated
- **Measured saving**: today's job 968 s at the median (889 to 1,053), this job 619 s
  (580 to 646)
- **Pull request**: none; `main.yml` stays as it is
- **Post-merge comparison**: not merged
- **Status**: complete

Notes: the method is in `own-job2-tasks-ubuntu`'s notes.

#### own-job2-others-macos: run the other six unit lanes without `test:unit:tasks` on macOS

- **Loop or stage**: Stage 2, restructuring jobs, builds and caches; a
  measurement for the user's decision (PP-1149)
- **Hypothesis**: the other six lanes end sooner when `test:unit:tasks` does not
  share their processors
- **Predicted saving**: as `own-job2-tasks-macos`
- **Falsifier**: as `own-job2-tasks-macos`
- **Experiment slug**: `own-job2-others-macos`
- **Base commit**: `002ccfc3` (the merge of PR #423)
- **Run IDs per arm**:
  - baseline: 53205297703, 53214681992 and 53221822701, of the slug
    `own-job2-today-macos`
  - candidate: 53209996434, 53217835357, 53224055658; 53216048332 had 5
    CPUs and does not count
- **Re-runs**: none
- **Decision**: a measurement only. PP-1149 recommends not to split: with all macOS
  jobs back on pull requests, the gain on "CI passed" is below the 120 s fixed
  before the trial
- **Speed classes**: not judged; three repetitions per job, macOS is not calibrated
- **Measured saving**: today's job 968 s at the median (889 to 1,053), this job 792 s
  (714 to 833). The longer job is 176 s shorter, 12 s above the forecast
- **Pull request**: none; `main.yml` stays as it is
- **Post-merge comparison**: not merged
- **Status**: complete

Notes: the method is in `own-job2-tasks-ubuntu`'s notes.

## Gate changes

#### test:integration:release-guard: prove the release guard on a test-loopback canary

Amended on 2026-12-28 (UTC), after the merge, on the user's decision
(option A): the entry also lists PR #358's own 8 renames, 4 per OS, in
`test_release.py` and `test_build.py`, which `measure:check-coverage`
refused as ordinary renames since the merge commit is a CI change.

- **Gate**: `test:integration:release-guard` in `test-integration` on `ubuntu-latest` and `macos-latest`, on pull requests and `main`: two release builds of the five loopback-seamed binaries (properties 1 and 2), their release `cargo check` (property 3) and the release launcher's `version` report (property 4)
- **Replaced by**:
  - property 1 (the scan sees the marker): the test-loopback canary built as a release binary with `test-loopback` and debug assertions on, refused by `_assert_no_test_loopback`, in `test:integration:release-guard`, `test-integration`, both OSes, pull request and `main` (in `prerelease`'s needs), slug `release-guard-canary-ubuntu`
  - property 1 on the `zigbuild` link path: the canary cross-compiled with `test-loopback` by the shipped artefacts' `cargo zigbuild` on each of the four release triples, its marker seen by the scan's predicate, in `cli_cross_compile`, run by `prerelease:prepare` and `release:prepare` in `main.yml`'s `prerelease` and `release` jobs, before anything is signed or published
  - property 2 (a clean build passes the scan): the canary built without `test-loopback` passing the scan, in the same lane; and the scan over every shipped artefact in `cli_cross_compile`, in `prerelease` and `release`
  - property 3 (the seam cannot ship): the release `cargo check --keep-going` over the five seamed binaries, unchanged, in the same lane
  - the canary's fidelity: its effective release profile and marker mechanism against the release jobs' build of the seamed binaries, the rustc flags cargo passed and a cargo-backed precedence check, in the same lane
  - property 4, commit half: `assert_staged_launchers_built_from` over the four staged launchers, in `prerelease:prepare` and `release:prepare`
  - property 4, build-stamp half: `assert_host_launcher_carries_build_stamp` on the host launcher's `version` report and `assert_staged_launchers_carry_build_stamp` over the four staged launchers, each a build timestamp between HEAD's commit time and the check, in `prerelease:prepare` and `release:prepare`, unit-tested in `test:unit:tasks`
- **Baseline references removed**: none
- **Baseline references replaced**:
  - test:integration:release-guard|ubuntu|tests/integration/release_guard/test_release_guard.py::test_a_release_binary_built_with_test_loopback_is_rejected[accelerator] by test:integration:release-guard|ubuntu|tests/integration/release_guard/test_release_guard.py::test_a_release_canary_built_with_test_loopback_is_rejected everywhere
  - test:integration:release-guard|ubuntu|tests/integration/release_guard/test_release_guard.py::test_a_release_binary_built_with_test_loopback_is_rejected[accelerator-linear] by test:integration:release-guard|ubuntu|tests/integration/release_guard/test_release_guard.py::test_a_release_canary_built_with_test_loopback_is_rejected everywhere
  - test:integration:release-guard|ubuntu|tests/integration/release_guard/test_release_guard.py::test_a_release_binary_built_with_test_loopback_is_rejected[accelerator-jira] by test:integration:release-guard|ubuntu|tests/integration/release_guard/test_release_guard.py::test_a_release_canary_built_with_test_loopback_is_rejected everywhere
  - test:integration:release-guard|ubuntu|tests/integration/release_guard/test_release_guard.py::test_a_release_binary_built_with_test_loopback_is_rejected[accelerator-research] by test:integration:release-guard|ubuntu|tests/integration/release_guard/test_release_guard.py::test_a_release_canary_built_with_test_loopback_is_rejected everywhere
  - test:integration:release-guard|ubuntu|tests/integration/release_guard/test_release_guard.py::test_a_release_binary_built_with_test_loopback_is_rejected[accelerator-shortcut] by test:integration:release-guard|ubuntu|tests/integration/release_guard/test_release_guard.py::test_a_release_canary_built_with_test_loopback_is_rejected everywhere
  - test:integration:release-guard|ubuntu|tests/integration/release_guard/test_release_guard.py::test_a_default_release_binary_passes_the_loopback_guard[accelerator] by test:integration:release-guard|ubuntu|tests/integration/release_guard/test_release_guard.py::test_a_default_release_canary_passes_the_loopback_guard everywhere
  - test:integration:release-guard|ubuntu|tests/integration/release_guard/test_release_guard.py::test_a_default_release_binary_passes_the_loopback_guard[accelerator-linear] by test:integration:release-guard|ubuntu|tests/integration/release_guard/test_release_guard.py::test_a_default_release_canary_passes_the_loopback_guard everywhere
  - test:integration:release-guard|ubuntu|tests/integration/release_guard/test_release_guard.py::test_a_default_release_binary_passes_the_loopback_guard[accelerator-jira] by test:integration:release-guard|ubuntu|tests/integration/release_guard/test_release_guard.py::test_a_default_release_canary_passes_the_loopback_guard everywhere
  - test:integration:release-guard|ubuntu|tests/integration/release_guard/test_release_guard.py::test_a_default_release_binary_passes_the_loopback_guard[accelerator-research] by test:integration:release-guard|ubuntu|tests/integration/release_guard/test_release_guard.py::test_a_default_release_canary_passes_the_loopback_guard everywhere
  - test:integration:release-guard|ubuntu|tests/integration/release_guard/test_release_guard.py::test_a_default_release_binary_passes_the_loopback_guard[accelerator-shortcut] by test:integration:release-guard|ubuntu|tests/integration/release_guard/test_release_guard.py::test_a_default_release_canary_passes_the_loopback_guard everywhere
  - test:integration:release-guard|ubuntu|tests/integration/release_guard/test_release_guard.py::test_a_release_launcher_reports_its_commit_and_build_time by test:unit:tasks|ubuntu|tests/unit/tasks/test_build.py::TestAssertLauncherCarriesBuildStamp::test_passes_on_an_in_window_stamp[whole-second] everywhere
  - test:integration:release-guard|macos|tests/integration/release_guard/test_release_guard.py::test_a_release_binary_built_with_test_loopback_is_rejected[accelerator] by test:integration:release-guard|macos|tests/integration/release_guard/test_release_guard.py::test_a_release_canary_built_with_test_loopback_is_rejected everywhere
  - test:integration:release-guard|macos|tests/integration/release_guard/test_release_guard.py::test_a_release_binary_built_with_test_loopback_is_rejected[accelerator-linear] by test:integration:release-guard|macos|tests/integration/release_guard/test_release_guard.py::test_a_release_canary_built_with_test_loopback_is_rejected everywhere
  - test:integration:release-guard|macos|tests/integration/release_guard/test_release_guard.py::test_a_release_binary_built_with_test_loopback_is_rejected[accelerator-jira] by test:integration:release-guard|macos|tests/integration/release_guard/test_release_guard.py::test_a_release_canary_built_with_test_loopback_is_rejected everywhere
  - test:integration:release-guard|macos|tests/integration/release_guard/test_release_guard.py::test_a_release_binary_built_with_test_loopback_is_rejected[accelerator-research] by test:integration:release-guard|macos|tests/integration/release_guard/test_release_guard.py::test_a_release_canary_built_with_test_loopback_is_rejected everywhere
  - test:integration:release-guard|macos|tests/integration/release_guard/test_release_guard.py::test_a_release_binary_built_with_test_loopback_is_rejected[accelerator-shortcut] by test:integration:release-guard|macos|tests/integration/release_guard/test_release_guard.py::test_a_release_canary_built_with_test_loopback_is_rejected everywhere
  - test:integration:release-guard|macos|tests/integration/release_guard/test_release_guard.py::test_a_default_release_binary_passes_the_loopback_guard[accelerator] by test:integration:release-guard|macos|tests/integration/release_guard/test_release_guard.py::test_a_default_release_canary_passes_the_loopback_guard everywhere
  - test:integration:release-guard|macos|tests/integration/release_guard/test_release_guard.py::test_a_default_release_binary_passes_the_loopback_guard[accelerator-linear] by test:integration:release-guard|macos|tests/integration/release_guard/test_release_guard.py::test_a_default_release_canary_passes_the_loopback_guard everywhere
  - test:integration:release-guard|macos|tests/integration/release_guard/test_release_guard.py::test_a_default_release_binary_passes_the_loopback_guard[accelerator-jira] by test:integration:release-guard|macos|tests/integration/release_guard/test_release_guard.py::test_a_default_release_canary_passes_the_loopback_guard everywhere
  - test:integration:release-guard|macos|tests/integration/release_guard/test_release_guard.py::test_a_default_release_binary_passes_the_loopback_guard[accelerator-research] by test:integration:release-guard|macos|tests/integration/release_guard/test_release_guard.py::test_a_default_release_canary_passes_the_loopback_guard everywhere
  - test:integration:release-guard|macos|tests/integration/release_guard/test_release_guard.py::test_a_default_release_binary_passes_the_loopback_guard[accelerator-shortcut] by test:integration:release-guard|macos|tests/integration/release_guard/test_release_guard.py::test_a_default_release_canary_passes_the_loopback_guard everywhere
  - test:integration:release-guard|macos|tests/integration/release_guard/test_release_guard.py::test_a_release_launcher_reports_its_commit_and_build_time by test:unit:tasks|macos|tests/unit/tasks/test_build.py::TestAssertLauncherCarriesBuildStamp::test_passes_on_an_in_window_stamp[whole-second] everywhere
  - test:integration:tasks|ubuntu|tests/integration/tasks/test_release.py::TestPrereleasePrepare::test_asserts_the_staged_launchers_were_built_from_head by test:integration:tasks|ubuntu|tests/integration/tasks/test_release.py::TestPrereleasePrepare::test_verifies_the_staged_launchers_after_the_cross_compile everywhere
  - test:integration:tasks|ubuntu|tests/integration/tasks/test_release.py::TestReleasePrepare::test_asserts_the_staged_launchers_were_built_from_head by test:integration:tasks|ubuntu|tests/integration/tasks/test_release.py::TestReleasePrepare::test_verifies_the_staged_launchers_after_the_cross_compile everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/test_build.py::TestCompilingBuilds::test_each_cross_compile_prints_cargos_messages_through_a_pty[cli] by test:unit:tasks|ubuntu|tests/unit/tasks/test_build.py::TestCompilingBuilds::test_the_cli_cross_compile_builds_the_shipped_binaries_then_the_canary everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/test_build.py::TestCompilingBuilds::test_each_cross_compile_prints_cargos_messages_through_a_pty[server] by test:unit:tasks|ubuntu|tests/unit/tasks/test_build.py::TestCompilingBuilds::test_the_server_cross_compile_prints_cargos_messages_through_a_pty everywhere
  - test:integration:tasks|macos|tests/integration/tasks/test_release.py::TestPrereleasePrepare::test_asserts_the_staged_launchers_were_built_from_head by test:integration:tasks|macos|tests/integration/tasks/test_release.py::TestPrereleasePrepare::test_verifies_the_staged_launchers_after_the_cross_compile everywhere
  - test:integration:tasks|macos|tests/integration/tasks/test_release.py::TestReleasePrepare::test_asserts_the_staged_launchers_were_built_from_head by test:integration:tasks|macos|tests/integration/tasks/test_release.py::TestReleasePrepare::test_verifies_the_staged_launchers_after_the_cross_compile everywhere
  - test:unit:tasks|macos|tests/unit/tasks/test_build.py::TestCompilingBuilds::test_each_cross_compile_prints_cargos_messages_through_a_pty[cli] by test:unit:tasks|macos|tests/unit/tasks/test_build.py::TestCompilingBuilds::test_the_cli_cross_compile_builds_the_shipped_binaries_then_the_canary everywhere
  - test:unit:tasks|macos|tests/unit/tasks/test_build.py::TestCompilingBuilds::test_each_cross_compile_prints_cargos_messages_through_a_pty[server] by test:unit:tasks|macos|tests/unit/tasks/test_build.py::TestCompilingBuilds::test_the_server_cross_compile_prints_cargos_messages_through_a_pty everywhere
- **Lanes removed from a pipeline**: none
- **Baseline checks removed**: none
- **Baseline checks moved**: none

#### test:unit:tasks at 97e6d2869c70: Name a gate that failed without a reason as reaching no verdict

Recorded on 2026-12-29 (UTC), after the merge, on the user's decision in PP-1095 to account for the baseline references this CI change removed or renamed with a gate change entry, rather than narrow the CI-change definition.

- **Gate**: `test:unit:tasks`'s tests of the CI experiment harness, on `ubuntu-latest` and `macos-latest`, on pull requests and `main`
- **Replaced by**: the renamed tests listed below
- **Baseline references removed**: none
- **Baseline references replaced**:
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_commands.py::test_a_refused_push_exits_by_the_class_of_its_refusal[GateFailedWithoutReasonError] by test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_commands.py::test_a_refused_push_exits_by_the_class_of_its_refusal[GateReachedNoVerdictError] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_runs.py::test_a_failed_gate_with_no_recognised_annotation_has_no_reason by test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_runs.py::test_a_failed_gate_with_no_recognised_annotation_reached_no_verdict everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_commands.py::test_a_refused_push_exits_by_the_class_of_its_refusal[GateFailedWithoutReasonError] by test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_commands.py::test_a_refused_push_exits_by_the_class_of_its_refusal[GateReachedNoVerdictError] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_runs.py::test_a_failed_gate_with_no_recognised_annotation_has_no_reason by test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_runs.py::test_a_failed_gate_with_no_recognised_annotation_reached_no_verdict everywhere
- **Lanes removed from a pipeline**: none
- **Baseline checks removed**: none
- **Baseline checks moved**: none

#### test:unit:tasks at c555f401140b: Run only the verified action refs in the experiment gate

Recorded on 2026-12-29 (UTC), after the merge, on the user's decision in PP-1095 to account for the baseline references this CI change removed or renamed with a gate change entry, rather than narrow the CI-change definition.

- **Gate**: `test:unit:tasks`'s tests of the CI experiment harness, on `ubuntu-latest` and `macos-latest`, on pull requests and `main`
- **Replaced by**: the renamed tests listed below
- **Baseline references removed**:
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_commands.py::test_a_refused_push_exits_by_the_class_of_its_refusal[ActionNotPinnedError] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_commands.py::test_generate_refuses_a_pipeline_without_the_gates_pinned_actions everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_guard.py::test_each_compliant_variant_breaks_no_rule[gate%20pins%20at%20other%20full%20SHAs] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_commands.py::test_a_refused_push_exits_by_the_class_of_its_refusal[ActionNotPinnedError] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_commands.py::test_generate_refuses_a_pipeline_without_the_gates_pinned_actions everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_guard.py::test_each_compliant_variant_breaks_no_rule[gate%20pins%20at%20other%20full%20SHAs] everywhere
- **Baseline references replaced**:
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_gate_job.py::test_the_gate_copies_its_action_pins_from_the_pipeline by test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_gate_job.py::test_the_gate_runs_only_the_verified_actions everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_generator.py::test_generating_leaves_the_pipelines_unchanged by test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_generator.py::test_generating_leaves_the_pipeline_unchanged everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_generator.py::test_the_gate_takes_its_action_pins_from_the_base by test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_generator.py::test_the_gate_runs_the_verified_actions_whatever_the_arm_pins everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_gate_job.py::test_the_gate_copies_its_action_pins_from_the_pipeline by test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_gate_job.py::test_the_gate_runs_only_the_verified_actions everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_generator.py::test_generating_leaves_the_pipelines_unchanged by test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_generator.py::test_generating_leaves_the_pipeline_unchanged everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_generator.py::test_the_gate_takes_its_action_pins_from_the_base by test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_generator.py::test_the_gate_runs_the_verified_actions_whatever_the_arm_pins everywhere
- **Lanes removed from a pipeline**: none
- **Baseline checks removed**: none
- **Baseline checks moved**: none

#### test:unit:tasks at 5129bdca62b4: Install the gate's tools from a config the gate writes itself

Recorded on 2026-12-29 (UTC), after the merge, on the user's decision in PP-1095 to account for the baseline references this CI change removed or renamed with a gate change entry, rather than narrow the CI-change definition.

- **Gate**: `test:unit:tasks`'s tests of the CI experiment harness, on `ubuntu-latest` and `macos-latest`, on pull requests and `main`
- **Replaced by**: the renamed tests listed below
- **Baseline references removed**: none
- **Baseline references replaced**:
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_guard.py::test_each_breakage_reports_exactly_its_rules[the%20gate%20tool%20install's%20mise_toml%20changed] by test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_guard.py::test_each_breakage_reports_exactly_its_rules[the%20gate%20mise%20install's%20mise_toml%20changed] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_guard.py::test_each_breakage_reports_exactly_its_rules[the%20gate%20tool%20install's%20working_directory%20changed] by test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_guard.py::test_each_breakage_reports_exactly_its_rules[the%20gate%20mise%20install's%20working_directory%20changed] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_guard.py::test_each_breakage_reports_exactly_its_rules[the%20gate%20tool%20install's%20mise_toml%20changed] by test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_guard.py::test_each_breakage_reports_exactly_its_rules[the%20gate%20mise%20install's%20mise_toml%20changed] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_guard.py::test_each_breakage_reports_exactly_its_rules[the%20gate%20tool%20install's%20working_directory%20changed] by test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_guard.py::test_each_breakage_reports_exactly_its_rules[the%20gate%20mise%20install's%20working_directory%20changed] everywhere
- **Lanes removed from a pipeline**: none
- **Baseline checks removed**: none
- **Baseline checks moved**: none

#### test:unit:tasks at e09b9fdfae28: Tell the operator to fetch a copy missing from the default root with measure:ci-run

Recorded on 2026-12-29 (UTC), after the merge, on the user's decision in PP-1095 to account for the baseline references this CI change removed or renamed with a gate change entry, rather than narrow the CI-change definition.

- **Gate**: `test:unit:tasks`'s tests of the CI timing tool, on `ubuntu-latest` and `macos-latest`, on pull requests and `main`
- **Replaced by**: the renamed tests listed below
- **Baseline references removed**: none
- **Baseline references replaced**:
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_run_copy.py::TestOpen::test_an_incomplete_copy_names_what_is_missing_and_the_remedy[False-preserve%20the%20copy] by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_run_copy.py::TestOpen::test_an_incomplete_copy_names_what_is_missing_and_the_remedy[False-False-preserve%20the%20copy] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_run_copy.py::TestOpen::test_an_incomplete_copy_names_what_is_missing_and_the_remedy[True-without%20--offline] by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_run_copy.py::TestOpen::test_an_incomplete_copy_names_what_is_missing_and_the_remedy[True-True-without%20--offline] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_run_copy.py::TestOpen::test_an_incomplete_copy_names_what_is_missing_and_the_remedy[False-preserve%20the%20copy] by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_run_copy.py::TestOpen::test_an_incomplete_copy_names_what_is_missing_and_the_remedy[False-False-preserve%20the%20copy] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_run_copy.py::TestOpen::test_an_incomplete_copy_names_what_is_missing_and_the_remedy[True-without%20--offline] by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_run_copy.py::TestOpen::test_an_incomplete_copy_names_what_is_missing_and_the_remedy[True-True-without%20--offline] everywhere
- **Lanes removed from a pipeline**: none
- **Baseline checks removed**: none
- **Baseline checks moved**: none

#### test:unit:tasks at 1a9b6e5a68dc: Count a repetition as landed only when its own jobs succeeded

Recorded on 2026-12-29 (UTC), after the merge, on the user's decision in PP-1095 to account for the baseline references this CI change removed or renamed with a gate change entry, rather than narrow the CI-change definition.

- **Gate**: `test:unit:tasks`'s tests of the CI experiment harness, on `ubuntu-latest` and `macos-latest`, on pull requests and `main`
- **Replaced by**: the renamed tests listed below
- **Baseline references removed**:
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_history.py::test_only_an_attempt_that_did_not_land_goes_uncounted[landed-True] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_history.py::test_only_an_attempt_that_did_not_land_goes_uncounted[landing-True] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_history.py::test_only_an_attempt_that_did_not_land_goes_uncounted[not%20landed-False] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_history.py::test_only_an_attempt_that_did_not_land_goes_uncounted[pending-True] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_runs.py::test_a_run_needing_no_jobs_listing_is_classified_from_the_run_alone[queued-success-in%20flight] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_history.py::test_only_an_attempt_that_did_not_land_goes_uncounted[landed-True] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_history.py::test_only_an_attempt_that_did_not_land_goes_uncounted[landing-True] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_history.py::test_only_an_attempt_that_did_not_land_goes_uncounted[not%20landed-False] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_history.py::test_only_an_attempt_that_did_not_land_goes_uncounted[pending-True] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_runs.py::test_a_run_needing_no_jobs_listing_is_classified_from_the_run_alone[queued-success-in%20flight] everywhere
- **Baseline references replaced**:
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_runs.py::test_a_completed_run_that_did_not_succeed_is_classified_by_its_gate[cancelled-jobs2-cancelled] by test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_runs.py::test_an_unsuccessful_run_is_classified_by_its_gate_and_carries_its_jobs[cancelled-jobs2-cancelled] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_runs.py::test_a_completed_run_that_did_not_succeed_is_classified_by_its_gate[cancelled-jobs3-cancelled] by test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_runs.py::test_an_unsuccessful_run_is_classified_by_its_gate_and_carries_its_jobs[cancelled-jobs3-cancelled] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_runs.py::test_a_completed_run_that_did_not_succeed_is_classified_by_its_gate[failure-jobs0-rejected%20by%20its%20gate] by test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_runs.py::test_an_unsuccessful_run_is_classified_by_its_gate_and_carries_its_jobs[failure-jobs0-rejected%20by%20its%20gate] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_runs.py::test_a_completed_run_that_did_not_succeed_is_classified_by_its_gate[failure-jobs1-gate%20passed] by test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_runs.py::test_an_unsuccessful_run_is_classified_by_its_gate_and_carries_its_jobs[failure-jobs1-gate%20passed] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_runs.py::test_a_completed_run_that_did_not_succeed_is_classified_by_its_gate[failure-jobs4-failed%20to%20start] by test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_runs.py::test_an_unsuccessful_run_is_classified_by_its_gate_and_carries_its_jobs[failure-jobs4-failed%20to%20start] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_runs.py::test_a_run_needing_no_jobs_listing_is_classified_from_the_run_alone[in_progress-success-in%20flight] by test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_runs.py::test_an_in_flight_run_listed_or_polled_reads_no_jobs[in_progress-listed] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_runs.py::test_a_run_needing_no_jobs_listing_is_classified_from_the_run_alone[in_progress-success-in%20flight] by test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_runs.py::test_an_in_flight_run_listed_or_polled_reads_no_jobs[in_progress-polled] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_runs.py::test_a_completed_run_that_did_not_succeed_is_classified_by_its_gate[cancelled-jobs2-cancelled] by test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_runs.py::test_an_unsuccessful_run_is_classified_by_its_gate_and_carries_its_jobs[cancelled-jobs2-cancelled] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_runs.py::test_a_completed_run_that_did_not_succeed_is_classified_by_its_gate[cancelled-jobs3-cancelled] by test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_runs.py::test_an_unsuccessful_run_is_classified_by_its_gate_and_carries_its_jobs[cancelled-jobs3-cancelled] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_runs.py::test_a_completed_run_that_did_not_succeed_is_classified_by_its_gate[failure-jobs0-rejected%20by%20its%20gate] by test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_runs.py::test_an_unsuccessful_run_is_classified_by_its_gate_and_carries_its_jobs[failure-jobs0-rejected%20by%20its%20gate] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_runs.py::test_a_completed_run_that_did_not_succeed_is_classified_by_its_gate[failure-jobs1-gate%20passed] by test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_runs.py::test_an_unsuccessful_run_is_classified_by_its_gate_and_carries_its_jobs[failure-jobs1-gate%20passed] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_runs.py::test_a_completed_run_that_did_not_succeed_is_classified_by_its_gate[failure-jobs4-failed%20to%20start] by test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_runs.py::test_an_unsuccessful_run_is_classified_by_its_gate_and_carries_its_jobs[failure-jobs4-failed%20to%20start] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_runs.py::test_a_run_needing_no_jobs_listing_is_classified_from_the_run_alone[in_progress-success-in%20flight] by test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_runs.py::test_an_in_flight_run_listed_or_polled_reads_no_jobs[in_progress-listed] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_runs.py::test_a_run_needing_no_jobs_listing_is_classified_from_the_run_alone[in_progress-success-in%20flight] by test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_runs.py::test_an_in_flight_run_listed_or_polled_reads_no_jobs[in_progress-polled] everywhere
- **Lanes removed from a pipeline**: none
- **Baseline checks removed**: none
- **Baseline checks moved**: none

#### test:unit:tasks at 9d7fa9426531: Record the runner-speed probe and keep it out of the judged timings

Recorded on 2026-12-29 (UTC), after the merge, on the user's decision in PP-1095 to account for the baseline references this CI change removed or renamed with a gate change entry, rather than narrow the CI-change definition.

- **Gate**: `test:unit:tasks`'s tests of the CI timing tool, on `ubuntu-latest` and `macos-latest`, on pull requests and `main`
- **Replaced by**: the renamed tests listed below
- **Baseline references removed**: none
- **Baseline references replaced**:
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_record.py::test_a_later_schema_version_is_unreadable_naming_the_file by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_record.py::test_any_other_schema_version_is_unreadable_naming_the_file[4] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_record.py::test_a_later_schema_version_is_unreadable_naming_the_file by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_record.py::test_any_other_schema_version_is_unreadable_naming_the_file[4] everywhere
- **Lanes removed from a pipeline**: none
- **Baseline checks removed**: none
- **Baseline checks moved**: none

#### test:unit:tasks at 8b0b6d6ddd99: Print landed and pending repetitions apart under one meaning each

Recorded on 2026-12-29 (UTC), after the merge, on the user's decision in PP-1095 to account for the baseline references this CI change removed or renamed with a gate change entry, rather than narrow the CI-change definition.

- **Gate**: `test:unit:tasks`'s tests of the CI experiment harness, on `ubuntu-latest` and `macos-latest`, on pull requests and `main`
- **Replaced by**: none
- **Baseline references removed**:
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_schedule.py::test_the_arm_with_fewer_landed_repetitions_goes_first[landed0-lacking0-baseline] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_schedule.py::test_the_arm_with_fewer_landed_repetitions_goes_first[landed1-lacking1-candidate] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_schedule.py::test_the_arm_with_fewer_landed_repetitions_goes_first[landed2-lacking2-baseline] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_schedule.py::test_the_arm_with_fewer_landed_repetitions_goes_first[landed3-lacking3-candidate] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_schedule.py::test_the_arm_with_fewer_landed_repetitions_goes_first[landed0-lacking0-baseline] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_schedule.py::test_the_arm_with_fewer_landed_repetitions_goes_first[landed1-lacking1-candidate] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_schedule.py::test_the_arm_with_fewer_landed_repetitions_goes_first[landed2-lacking2-baseline] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_schedule.py::test_the_arm_with_fewer_landed_repetitions_goes_first[landed3-lacking3-candidate] everywhere
- **Baseline references replaced**: none
- **Lanes removed from a pipeline**: none
- **Baseline checks removed**: none
- **Baseline checks moved**: none

#### test:unit:tasks at 7803472d8c21: Give a run listed in flight a type of its own

Recorded on 2026-12-29 (UTC), after the merge, on the user's decision in PP-1095 to account for the baseline references this CI change removed or renamed with a gate change entry, rather than narrow the CI-change definition.

- **Gate**: `test:unit:tasks`'s tests of the CI experiment harness, on `ubuntu-latest` and `macos-latest`, on pull requests and `main`
- **Replaced by**: the renamed tests listed below
- **Baseline references removed**:
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_runs.py::test_a_known_runs_status_is_read_from_the_run_itself[in_progress-success-jobs0-in%20flight] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_runs.py::test_a_known_runs_status_is_read_from_the_run_itself[in_progress-success-jobs0-in%20flight] everywhere
- **Baseline references replaced**:
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_runs.py::test_a_known_runs_status_is_read_from_the_run_itself[completed-failure-jobs2-rejected%20by%20its%20gate] by test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_runs.py::test_a_known_runs_status_is_read_from_the_run_itself[completed-failure-jobs1-rejected%20by%20its%20gate] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_runs.py::test_a_known_runs_status_is_read_from_the_run_itself[completed-success-jobs1-gate%20passed] by test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_runs.py::test_a_known_runs_status_is_read_from_the_run_itself[completed-success-jobs0-gate%20passed] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_runs.py::test_a_run_needing_no_jobs_listing_is_classified_from_the_run_alone[completed-startup_failure-failed%20to%20start] by test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_runs.py::test_a_run_needing_no_jobs_listing_is_classified_from_the_run_alone[startup_failure-failed%20to%20start-the%20run%20started%20no%20job] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_runs.py::test_a_run_needing_no_jobs_listing_is_classified_from_the_run_alone[completed-success-gate%20passed] by test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_runs.py::test_a_run_needing_no_jobs_listing_is_classified_from_the_run_alone[success-gate%20passed-the%20run%20succeeded,%20so%20every%20job%20did] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_runs.py::test_a_known_runs_status_is_read_from_the_run_itself[completed-failure-jobs2-rejected%20by%20its%20gate] by test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_runs.py::test_a_known_runs_status_is_read_from_the_run_itself[completed-failure-jobs1-rejected%20by%20its%20gate] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_runs.py::test_a_known_runs_status_is_read_from_the_run_itself[completed-success-jobs1-gate%20passed] by test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_runs.py::test_a_known_runs_status_is_read_from_the_run_itself[completed-success-jobs0-gate%20passed] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_runs.py::test_a_run_needing_no_jobs_listing_is_classified_from_the_run_alone[completed-startup_failure-failed%20to%20start] by test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_runs.py::test_a_run_needing_no_jobs_listing_is_classified_from_the_run_alone[startup_failure-failed%20to%20start-the%20run%20started%20no%20job] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_runs.py::test_a_run_needing_no_jobs_listing_is_classified_from_the_run_alone[completed-success-gate%20passed] by test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_runs.py::test_a_run_needing_no_jobs_listing_is_classified_from_the_run_alone[success-gate%20passed-the%20run%20succeeded,%20so%20every%20job%20did] everywhere
- **Lanes removed from a pipeline**: none
- **Baseline checks removed**: none
- **Baseline checks moved**: none

#### test:unit:tasks at e3b520d32a01: Hand mise the job token in main.yml and withdraw its copy off main

Recorded on 2026-12-29 (UTC), after the merge, on the user's decision in PP-1095 to account for the baseline references this CI change removed or renamed with a gate change entry, rather than narrow the CI-change definition.

- **Gate**: `test:unit:tasks`'s tests of the main pipeline's rust cache rules, on `ubuntu-latest` and `macos-latest`, on pull requests and `main`
- **Replaced by**: none
- **Baseline references removed**:
  - test:unit:tasks|ubuntu|tests/unit/tasks/test_rust_cache_workflow.py::test_each_fixture_reports_only_the_rule_it_breaks[a-mise-action-given-the-token-on-every-ref] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/test_rust_cache_workflow.py::test_each_fixture_reports_only_the_rule_it_breaks[a-mise-action-left-to-its-default-token] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/test_rust_cache_workflow.py::test_each_fixture_reports_only_the_rule_it_breaks[a-mise-action-given-the-token-on-every-ref] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/test_rust_cache_workflow.py::test_each_fixture_reports_only_the_rule_it_breaks[a-mise-action-left-to-its-default-token] everywhere
- **Baseline references replaced**: none
- **Lanes removed from a pipeline**: none
- **Baseline checks removed**: none
- **Baseline checks moved**: none

#### test:unit:tasks at 20ff4f86fc5d: Judge experiment arms within each runner speed class

Recorded on 2026-12-29 (UTC), after the merge, on the user's decision in PP-1095 to account for the baseline references this CI change removed or renamed with a gate change entry, rather than narrow the CI-change definition.

- **Gate**: `test:unit:tasks`'s tests of the CI timing tool, on `ubuntu-latest` and `macos-latest`, on pull requests and `main`
- **Replaced by**: the renamed tests listed below
- **Baseline references removed**: none
- **Baseline references replaced**:
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestCriticalPaths::test_a_critical_path_under_test_outside_macos_is_refused[macos-intel] by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestCriticalPaths::test_a_critical_path_under_test_outside_macos_is_refused[per%20speed%20class-macos-intel] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestCriticalPaths::test_a_critical_path_under_test_outside_macos_is_refused[macos-intel] by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestCriticalPaths::test_a_critical_path_under_test_outside_macos_is_refused[pooled-macos-intel] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestCriticalPaths::test_a_critical_path_under_test_outside_macos_is_refused[ubuntu] by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestCriticalPaths::test_a_critical_path_under_test_outside_macos_is_refused[per%20speed%20class-ubuntu] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestCriticalPaths::test_a_critical_path_under_test_outside_macos_is_refused[ubuntu] by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestCriticalPaths::test_a_critical_path_under_test_outside_macos_is_refused[pooled-ubuntu] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestCriticalPaths::test_arms_mixing_pull_request_and_main_paths_are_refused by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestCriticalPaths::test_arms_mixing_pull_request_and_main_paths_are_refused[per%20speed%20class] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestCriticalPaths::test_arms_mixing_pull_request_and_main_paths_are_refused by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestCriticalPaths::test_arms_mixing_pull_request_and_main_paths_are_refused[pooled] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestCriticalPaths::test_outside_a_macos_stratum_paths_are_not_compared by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestCriticalPaths::test_outside_a_macos_stratum_paths_are_not_compared[per%20speed%20class] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestCriticalPaths::test_outside_a_macos_stratum_paths_are_not_compared by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestCriticalPaths::test_outside_a_macos_stratum_paths_are_not_compared[pooled] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_failed_task_in_a_candidate_repetition_rejects by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_failed_task_in_a_candidate_repetition_rejects[per%20speed%20class] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_failed_task_in_a_candidate_repetition_rejects by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_failed_task_in_a_candidate_repetition_rejects[pooled] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_gate_job_is_no_figure_under_test by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_gate_job_is_no_figure_under_test[per%20speed%20class] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_gate_job_is_no_figure_under_test by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_gate_job_is_no_figure_under_test[pooled] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_repetition_off_the_cpu_count_is_left_out_of_its_figure by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_repetition_off_the_cpu_count_is_left_out_of_its_figure[per%20speed%20class] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_repetition_off_the_cpu_count_is_left_out_of_its_figure by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_repetition_off_the_cpu_count_is_left_out_of_its_figure[pooled] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_repetition_without_the_lane_counts_zero by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_repetition_without_the_lane_counts_zero[per%20speed%20class] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_repetition_without_the_lane_counts_zero by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_repetition_without_the_lane_counts_zero[pooled] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_repetitions_tasks_are_figures_of_its_slug_on_its_os[macos] by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_repetitions_tasks_are_figures_of_its_slug_on_its_os[per%20speed%20class-macos] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_repetitions_tasks_are_figures_of_its_slug_on_its_os[macos] by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_repetitions_tasks_are_figures_of_its_slug_on_its_os[pooled-macos] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_repetitions_tasks_are_figures_of_its_slug_on_its_os[ubuntu] by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_repetitions_tasks_are_figures_of_its_slug_on_its_os[per%20speed%20class-ubuntu] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_repetitions_tasks_are_figures_of_its_slug_on_its_os[ubuntu] by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_repetitions_tasks_are_figures_of_its_slug_on_its_os[pooled-ubuntu] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_run_holding_the_other_arms_repetitions_is_refused_naming_it[baseline-candidate] by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_run_holding_the_other_arms_repetitions_is_refused_naming_it[per%20speed%20class-baseline-candidate] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_run_holding_the_other_arms_repetitions_is_refused_naming_it[baseline-candidate] by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_run_holding_the_other_arms_repetitions_is_refused_naming_it[pooled-baseline-candidate] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_run_holding_the_other_arms_repetitions_is_refused_naming_it[candidate-baseline] by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_run_holding_the_other_arms_repetitions_is_refused_naming_it[per%20speed%20class-candidate-baseline] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_run_holding_the_other_arms_repetitions_is_refused_naming_it[candidate-baseline] by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_run_holding_the_other_arms_repetitions_is_refused_naming_it[pooled-candidate-baseline] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_slower_candidate_regresses_its_experiment_figure by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_slower_candidate_regresses_its_experiment_figure[per%20speed%20class] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_slower_candidate_regresses_its_experiment_figure by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_slower_candidate_regresses_its_experiment_figure[pooled] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_top_up_adds_its_repetitions_to_its_arm[macos] by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_top_up_adds_its_repetitions_to_its_arm[per%20speed%20class-macos] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_top_up_adds_its_repetitions_to_its_arm[macos] by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_top_up_adds_its_repetitions_to_its_arm[pooled-macos] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_top_up_adds_its_repetitions_to_its_arm[ubuntu] by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_top_up_adds_its_repetitions_to_its_arm[per%20speed%20class-ubuntu] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_top_up_adds_its_repetitions_to_its_arm[ubuntu] by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_top_up_adds_its_repetitions_to_its_arm[pooled-ubuntu] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_an_arm_of_four_landed_repetitions_is_too_few by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_an_arm_of_four_landed_repetitions_is_too_few[per%20speed%20class] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_an_arm_of_four_landed_repetitions_is_too_few by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_an_arm_of_four_landed_repetitions_is_too_few[pooled] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_every_repetition_is_one_value_of_its_slug_on_its_os[macos] by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_every_repetition_is_one_value_of_its_slug_on_its_os[per%20speed%20class-macos] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_every_repetition_is_one_value_of_its_slug_on_its_os[macos] by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_every_repetition_is_one_value_of_its_slug_on_its_os[pooled-macos] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_every_repetition_is_one_value_of_its_slug_on_its_os[ubuntu] by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_every_repetition_is_one_value_of_its_slug_on_its_os[per%20speed%20class-ubuntu] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_every_repetition_is_one_value_of_its_slug_on_its_os[ubuntu] by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_every_repetition_is_one_value_of_its_slug_on_its_os[pooled-ubuntu] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_gate_jobs_give_no_figure_and_are_never_left_out by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_gate_jobs_give_no_figure_and_are_never_left_out[per%20speed%20class] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_gate_jobs_give_no_figure_and_are_never_left_out by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_gate_jobs_give_no_figure_and_are_never_left_out[pooled] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_two_oses_are_never_one_figure by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_two_oses_are_never_one_figure[per%20speed%20class] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_two_oses_are_never_one_figure by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_two_oses_are_never_one_figure[pooled] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_two_slugs_are_never_one_figure by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_two_slugs_are_never_one_figure[per%20speed%20class] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_two_slugs_are_never_one_figure by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_two_slugs_are_never_one_figure[pooled] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFailingCandidateRuns::test_a_failed_task_in_a_run_left_out_as_not_qualifying_rejects by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFailingCandidateRuns::test_a_failed_task_in_a_run_left_out_as_not_qualifying_rejects[per%20speed%20class] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFailingCandidateRuns::test_a_failed_task_in_a_run_left_out_as_not_qualifying_rejects by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFailingCandidateRuns::test_a_failed_task_in_a_run_left_out_as_not_qualifying_rejects[pooled] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFailingCandidateRuns::test_a_failed_task_in_the_baseline_does_not_reject by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFailingCandidateRuns::test_a_failed_task_in_the_baseline_does_not_reject[per%20speed%20class] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFailingCandidateRuns::test_a_failed_task_in_the_baseline_does_not_reject by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFailingCandidateRuns::test_a_failed_task_in_the_baseline_does_not_reject[pooled] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFailingCandidateRuns::test_a_task_failing_in_a_job_outside_the_stratum_still_rejects by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFailingCandidateRuns::test_a_task_failing_in_a_job_outside_the_stratum_still_rejects[per%20speed%20class] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFailingCandidateRuns::test_a_task_failing_in_a_job_outside_the_stratum_still_rejects by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFailingCandidateRuns::test_a_task_failing_in_a_job_outside_the_stratum_still_rejects[pooled] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFailingCandidateRuns::test_an_arm_improved_but_for_one_failed_task_is_rejected by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFailingCandidateRuns::test_an_arm_improved_but_for_one_failed_task_is_rejected[per%20speed%20class] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFailingCandidateRuns::test_an_arm_improved_but_for_one_failed_task_is_rejected by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFailingCandidateRuns::test_an_arm_improved_but_for_one_failed_task_is_rejected[pooled] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFailingCandidateRuns::test_the_same_arm_without_the_failure_is_accepted by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFailingCandidateRuns::test_the_same_arm_without_the_failure_is_accepted[per%20speed%20class] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFailingCandidateRuns::test_the_same_arm_without_the_failure_is_accepted by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFailingCandidateRuns::test_the_same_arm_without_the_failure_is_accepted[pooled] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFigureUnderTest::test_a_bare_task_run_in_several_steps_is_ambiguous by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFigureUnderTest::test_a_bare_task_run_in_several_steps_is_ambiguous[per%20speed%20class] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFigureUnderTest::test_a_bare_task_run_in_several_steps_is_ambiguous by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFigureUnderTest::test_a_bare_task_run_in_several_steps_is_ambiguous[pooled] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFigureUnderTest::test_an_unknown_figure_lists_the_figures_in_the_stratum by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFigureUnderTest::test_an_unknown_figure_lists_the_figures_in_the_stratum[per%20speed%20class] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFigureUnderTest::test_an_unknown_figure_lists_the_figures_in_the_stratum by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFigureUnderTest::test_an_unknown_figure_lists_the_figures_in_the_stratum[pooled] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_fallen_lowest_count_is_rejected by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_fallen_lowest_count_is_rejected[per%20speed%20class] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_fallen_lowest_count_is_rejected by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_fallen_lowest_count_is_rejected[pooled] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_lane_absent_from_one_candidate_run_falls_to_zero by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_lane_absent_from_one_candidate_run_falls_to_zero[per%20speed%20class] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_lane_absent_from_one_candidate_run_falls_to_zero by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_lane_absent_from_one_candidate_run_falls_to_zero[pooled] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_lane_absent_from_the_candidate_is_rejected by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_lane_absent_from_the_candidate_is_rejected[per%20speed%20class] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_lane_absent_from_the_candidate_is_rejected by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_lane_absent_from_the_candidate_is_rejected[pooled] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_lane_in_one_leg_of_a_matrix_is_not_absent_from_the_other by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_lane_in_one_leg_of_a_matrix_is_not_absent_from_the_other[per%20speed%20class] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_lane_in_one_leg_of_a_matrix_is_not_absent_from_the_other by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_lane_in_one_leg_of_a_matrix_is_not_absent_from_the_other[pooled] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_lane_moved_to_another_job_of_the_os_has_not_fallen by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_lane_moved_to_another_job_of_the_os_has_not_fallen[per%20speed%20class] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_lane_moved_to_another_job_of_the_os_has_not_fallen by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_lane_moved_to_another_job_of_the_os_has_not_fallen[pooled] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_lane_of_a_run_admitting_no_job_is_listed_as_left_out by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_lane_of_a_run_admitting_no_job_is_listed_as_left_out[per%20speed%20class] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_lane_of_a_run_admitting_no_job_is_listed_as_left_out by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_lane_of_a_run_admitting_no_job_is_listed_as_left_out[pooled] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_lowest_count_equal_to_the_baselines_is_no_fall by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_lowest_count_equal_to_the_baselines_is_no_fall[per%20speed%20class] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_lowest_count_equal_to_the_baselines_is_no_fall by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_lowest_count_equal_to_the_baselines_is_no_fall[pooled] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestNotJudged::test_a_figure_with_fewer_than_5_baseline_values_is_not_judged by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestNotJudged::test_a_figure_with_fewer_than_5_baseline_values_is_not_judged[per%20speed%20class] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestNotJudged::test_a_figure_with_fewer_than_5_baseline_values_is_not_judged by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestNotJudged::test_a_figure_with_fewer_than_5_baseline_values_is_not_judged[pooled] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestNotJudged::test_a_figure_with_fewer_than_5_values_is_not_judged by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestNotJudged::test_a_figure_with_fewer_than_5_values_is_not_judged[per%20speed%20class] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestNotJudged::test_a_figure_with_fewer_than_5_values_is_not_judged by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestNotJudged::test_a_figure_with_fewer_than_5_values_is_not_judged[pooled] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestQualifyingOnly::test_every_non_qualifying_run_is_left_out by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestQualifyingOnly::test_every_non_qualifying_run_is_left_out[per%20speed%20class] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestQualifyingOnly::test_every_non_qualifying_run_is_left_out by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestQualifyingOnly::test_every_non_qualifying_run_is_left_out[pooled] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestQualifyingOnly::test_without_it_a_non_qualifying_run_is_compared by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestQualifyingOnly::test_without_it_a_non_qualifying_run_is_compared[per%20speed%20class] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestQualifyingOnly::test_without_it_a_non_qualifying_run_is_compared by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestQualifyingOnly::test_without_it_a_non_qualifying_run_is_compared[pooled] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestRepeatedRuns::test_a_run_given_twice_is_refused_naming_it[across%20the%20arms] by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestRepeatedRuns::test_a_run_given_twice_is_refused_naming_it[per%20speed%20class-across%20the%20arms] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestRepeatedRuns::test_a_run_given_twice_is_refused_naming_it[across%20the%20arms] by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestRepeatedRuns::test_a_run_given_twice_is_refused_naming_it[pooled-across%20the%20arms] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestRepeatedRuns::test_a_run_given_twice_is_refused_naming_it[within%20an%20arm] by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestRepeatedRuns::test_a_run_given_twice_is_refused_naming_it[per%20speed%20class-within%20an%20arm] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestRepeatedRuns::test_a_run_given_twice_is_refused_naming_it[within%20an%20arm] by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestRepeatedRuns::test_a_run_given_twice_is_refused_naming_it[pooled-within%20an%20arm] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestRepeatedRuns::test_two_attempts_of_one_run_are_two_runs by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestRepeatedRuns::test_two_attempts_of_one_run_are_two_runs[per%20speed%20class] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestRepeatedRuns::test_two_attempts_of_one_run_are_two_runs by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestRepeatedRuns::test_two_attempts_of_one_run_are_two_runs[pooled] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestSpreads::test_a_jobs_spread_is_its_median_minimum_and_maximum by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestSpreads::test_a_jobs_spread_is_its_median_minimum_and_maximum[per%20speed%20class] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestSpreads::test_a_jobs_spread_is_its_median_minimum_and_maximum by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestSpreads::test_a_jobs_spread_is_its_median_minimum_and_maximum[pooled] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestSpreads::test_a_task_run_in_more_than_one_step_is_named_with_its_step by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestSpreads::test_a_task_run_in_more_than_one_step_is_named_with_its_step[per%20speed%20class] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestSpreads::test_a_task_run_in_more_than_one_step_is_named_with_its_step by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestSpreads::test_a_task_run_in_more_than_one_step_is_named_with_its_step[pooled] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestSpreads::test_a_tasks_timing_and_crates_are_figures_of_their_job by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestSpreads::test_a_tasks_timing_and_crates_are_figures_of_their_job[per%20speed%20class] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestSpreads::test_a_tasks_timing_and_crates_are_figures_of_their_job by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestSpreads::test_a_tasks_timing_and_crates_are_figures_of_their_job[pooled] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestSpreads::test_the_arms_name_their_resolved_runs by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestSpreads::test_the_arms_name_their_resolved_runs[per%20speed%20class] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestSpreads::test_the_arms_name_their_resolved_runs by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestSpreads::test_the_arms_name_their_resolved_runs[pooled] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_critical_path_that_is_not_reported_is_left_out by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_critical_path_that_is_not_reported_is_left_out[per%20speed%20class] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_critical_path_that_is_not_reported_is_left_out by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_critical_path_that_is_not_reported_is_left_out[pooled] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_critical_path_through_a_job_off_the_cpu_count_is_left_out by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_critical_path_through_a_job_off_the_cpu_count_is_left_out[per%20speed%20class] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_critical_path_through_a_job_off_the_cpu_count_is_left_out by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_critical_path_through_a_job_off_the_cpu_count_is_left_out[pooled] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_critical_path_with_its_ubuntu_job_on_4_cpus_is_admitted by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_critical_path_with_its_ubuntu_job_on_4_cpus_is_admitted[per%20speed%20class] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_critical_path_with_its_ubuntu_job_on_4_cpus_is_admitted by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_critical_path_with_its_ubuntu_job_on_4_cpus_is_admitted[pooled] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_failed_job_completed_and_is_admitted by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_failed_job_completed_and_is_admitted[per%20speed%20class] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_failed_job_completed_and_is_admitted by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_failed_job_completed_and_is_admitted[pooled] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_job_on_another_os_is_not_in_the_stratum by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_job_on_another_os_is_not_in_the_stratum[per%20speed%20class] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_job_on_another_os_is_not_in_the_stratum by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_job_on_another_os_is_not_in_the_stratum[pooled] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_job_outside_the_stratum_is_left_out_with_its_run[job_fields0-the%20job%20ran%20off%20the%20stratum's%20CPU%20count] by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_job_outside_the_stratum_is_left_out_with_its_run[per%20speed%20class-job_fields0-the%20job%20ran%20off%20the%20stratum's%20CPU%20count] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_job_outside_the_stratum_is_left_out_with_its_run[job_fields0-the%20job%20ran%20off%20the%20stratum's%20CPU%20count] by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_job_outside_the_stratum_is_left_out_with_its_run[pooled-job_fields0-the%20job%20ran%20off%20the%20stratum's%20CPU%20count] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_job_outside_the_stratum_is_left_out_with_its_run[job_fields1-the%20job%20did%20not%20complete] by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_job_outside_the_stratum_is_left_out_with_its_run[per%20speed%20class-job_fields1-the%20job%20did%20not%20complete] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_job_outside_the_stratum_is_left_out_with_its_run[job_fields1-the%20job%20did%20not%20complete] by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_job_outside_the_stratum_is_left_out_with_its_run[pooled-job_fields1-the%20job%20did%20not%20complete] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_job_outside_the_stratum_is_left_out_with_its_run[job_fields2-the%20job%20ran%20with%20no%20reported%20CPU%20count] by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_job_outside_the_stratum_is_left_out_with_its_run[per%20speed%20class-job_fields2-the%20job%20ran%20with%20no%20reported%20CPU%20count] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_job_outside_the_stratum_is_left_out_with_its_run[job_fields2-the%20job%20ran%20with%20no%20reported%20CPU%20count] by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_job_outside_the_stratum_is_left_out_with_its_run[pooled-job_fields2-the%20job%20ran%20with%20no%20reported%20CPU%20count] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_skipped_job_is_left_out_as_not_completed by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_skipped_job_is_left_out_as_not_completed[per%20speed%20class] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_skipped_job_is_left_out_as_not_completed by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_skipped_job_is_left_out_as_not_completed[pooled] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_an_ubuntu_job_is_admitted_on_any_cpu_count by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_an_ubuntu_job_is_admitted_on_any_cpu_count[per%20speed%20class] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_an_ubuntu_job_is_admitted_on_any_cpu_count by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_an_ubuntu_job_is_admitted_on_any_cpu_count[pooled] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheComparisonDocument::test_it_carries_schema_version_1 by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheComparisonDocument::test_it_carries_schema_version_2 everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheComparisonDocument::test_it_round_trips by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheComparisonDocument::test_it_round_trips[per%20speed%20class] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheComparisonDocument::test_it_round_trips by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheComparisonDocument::test_it_round_trips[pooled] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_candidate_median_equal_to_the_baseline_minimum_is_within_noise by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_candidate_median_equal_to_the_baseline_minimum_is_within_noise[per%20speed%20class] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_candidate_median_equal_to_the_baseline_minimum_is_within_noise by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_candidate_median_equal_to_the_baseline_minimum_is_within_noise[pooled] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_crate_count_rising_from_zero_is_rejected by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_crate_count_rising_from_zero_is_rejected[per%20speed%20class] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_crate_count_rising_from_zero_is_rejected by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_crate_count_rising_from_zero_is_rejected[pooled] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_critical_path_above_the_baseline_maximum_is_rejected by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_critical_path_above_the_baseline_maximum_is_rejected[per%20speed%20class] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_critical_path_above_the_baseline_maximum_is_rejected by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_critical_path_above_the_baseline_maximum_is_rejected[pooled] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_critical_path_below_the_baseline_minimum_is_accepted by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_critical_path_below_the_baseline_minimum_is_accepted[per%20speed%20class] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_critical_path_below_the_baseline_minimum_is_accepted by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_critical_path_below_the_baseline_minimum_is_accepted[pooled] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_critical_path_equal_to_the_baseline_maximum_is_no_regression by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_critical_path_equal_to_the_baseline_maximum_is_no_regression[per%20speed%20class] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_critical_path_equal_to_the_baseline_maximum_is_no_regression by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_critical_path_equal_to_the_baseline_maximum_is_no_regression[pooled] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_job_median_above_the_baseline_maximum_is_rejected by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_job_median_above_the_baseline_maximum_is_rejected[per%20speed%20class] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_job_median_above_the_baseline_maximum_is_rejected by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_job_median_above_the_baseline_maximum_is_rejected[pooled] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_job_median_below_the_baseline_minimum_is_accepted by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_job_median_below_the_baseline_minimum_is_accepted[per%20speed%20class] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_job_median_below_the_baseline_minimum_is_accepted by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_job_median_below_the_baseline_minimum_is_accepted[pooled] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_job_median_equal_to_the_baseline_maximum_is_no_regression by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_job_median_equal_to_the_baseline_maximum_is_no_regression[per%20speed%20class] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_job_median_equal_to_the_baseline_maximum_is_no_regression by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_job_median_equal_to_the_baseline_maximum_is_no_regression[pooled] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_task_below_the_baseline_minimum_is_accepted by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_task_below_the_baseline_minimum_is_accepted[per%20speed%20class] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_task_below_the_baseline_minimum_is_accepted by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_task_below_the_baseline_minimum_is_accepted[pooled] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_task_rising_by_exactly_5_percent_is_no_regression by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_task_rising_by_exactly_5_percent_is_no_regression[per%20speed%20class] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_task_rising_by_exactly_5_percent_is_no_regression by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_task_rising_by_exactly_5_percent_is_no_regression[pooled] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_task_rising_by_more_than_5_percent_is_rejected by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_task_rising_by_more_than_5_percent_is_rejected[per%20speed%20class] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_task_rising_by_more_than_5_percent_is_rejected by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_task_rising_by_more_than_5_percent_is_rejected[pooled] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_another_task_rising_rejects_a_task_under_test_that_improved by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_another_task_rising_rejects_a_task_under_test_that_improved[per%20speed%20class] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_another_task_rising_rejects_a_task_under_test_that_improved by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_another_task_rising_rejects_a_task_under_test_that_improved[pooled] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTooFewRuns::test_a_baseline_of_4_counted_runs_judges_nothing by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTooFewRuns::test_a_baseline_of_4_counted_runs_judges_nothing[per%20speed%20class] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTooFewRuns::test_a_baseline_of_4_counted_runs_judges_nothing by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTooFewRuns::test_a_baseline_of_4_counted_runs_judges_nothing[pooled] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTooFewRuns::test_a_non_qualifying_run_is_not_counted_when_only_qualifying_runs_are by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTooFewRuns::test_a_non_qualifying_run_is_not_counted_when_only_qualifying_runs_are[per%20speed%20class] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTooFewRuns::test_a_non_qualifying_run_is_not_counted_when_only_qualifying_runs_are by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTooFewRuns::test_a_non_qualifying_run_is_not_counted_when_only_qualifying_runs_are[pooled] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTooFewRuns::test_a_run_whose_job_under_test_is_left_out_is_not_counted by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTooFewRuns::test_a_run_whose_job_under_test_is_left_out_is_not_counted[per%20speed%20class] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTooFewRuns::test_a_run_whose_job_under_test_is_left_out_is_not_counted by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTooFewRuns::test_a_run_whose_job_under_test_is_left_out_is_not_counted[pooled] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTooFewRuns::test_an_arm_of_4_counted_runs_judges_nothing_not_even_a_regression by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTooFewRuns::test_an_arm_of_4_counted_runs_judges_nothing_not_even_a_regression[per%20speed%20class] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTooFewRuns::test_an_arm_of_4_counted_runs_judges_nothing_not_even_a_regression by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTooFewRuns::test_an_arm_of_4_counted_runs_judges_nothing_not_even_a_regression[pooled] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestValuesNotReported::test_a_job_whose_time_is_not_reported_is_listed_as_left_out by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestValuesNotReported::test_a_job_whose_time_is_not_reported_is_listed_as_left_out[per%20speed%20class] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestValuesNotReported::test_a_job_whose_time_is_not_reported_is_listed_as_left_out by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestValuesNotReported::test_a_job_whose_time_is_not_reported_is_listed_as_left_out[pooled] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestValuesNotReported::test_a_lane_count_not_reported_is_listed_as_left_out by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestValuesNotReported::test_a_lane_count_not_reported_is_listed_as_left_out[per%20speed%20class] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestValuesNotReported::test_a_lane_count_not_reported_is_listed_as_left_out by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestValuesNotReported::test_a_lane_count_not_reported_is_listed_as_left_out[pooled] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestValuesNotReported::test_a_task_without_its_finished_in_line_is_listed_as_left_out by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestValuesNotReported::test_a_task_without_its_finished_in_line_is_listed_as_left_out[per%20speed%20class] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestValuesNotReported::test_a_task_without_its_finished_in_line_is_listed_as_left_out by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestValuesNotReported::test_a_task_without_its_finished_in_line_is_listed_as_left_out[pooled] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison_report.py::test_a_spread_is_printed_exactly_as_the_document_holds_it by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison_report.py::test_a_judged_classs_regressions_and_figures_not_judged_are_listed everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison_report.py::test_each_figures_spread_is_printed_per_arm_in_its_unit by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison_report.py::test_each_classs_spreads_are_printed_per_arm_in_their_unit everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison_report.py::test_failing_tasks_regressions_and_figures_not_judged_are_listed by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison_report.py::test_failing_tasks_are_listed everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison_report.py::test_failing_tasks_regressions_and_figures_not_judged_are_listed by test:unit:tasks|ubuntu|tests/unit/tasks/shared/ci_timing/test_comparison_report.py::test_a_judged_classs_regressions_and_figures_not_judged_are_listed everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestCriticalPaths::test_a_critical_path_under_test_outside_macos_is_refused[macos-intel] by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestCriticalPaths::test_a_critical_path_under_test_outside_macos_is_refused[per%20speed%20class-macos-intel] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestCriticalPaths::test_a_critical_path_under_test_outside_macos_is_refused[macos-intel] by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestCriticalPaths::test_a_critical_path_under_test_outside_macos_is_refused[pooled-macos-intel] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestCriticalPaths::test_a_critical_path_under_test_outside_macos_is_refused[ubuntu] by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestCriticalPaths::test_a_critical_path_under_test_outside_macos_is_refused[per%20speed%20class-ubuntu] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestCriticalPaths::test_a_critical_path_under_test_outside_macos_is_refused[ubuntu] by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestCriticalPaths::test_a_critical_path_under_test_outside_macos_is_refused[pooled-ubuntu] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestCriticalPaths::test_arms_mixing_pull_request_and_main_paths_are_refused by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestCriticalPaths::test_arms_mixing_pull_request_and_main_paths_are_refused[per%20speed%20class] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestCriticalPaths::test_arms_mixing_pull_request_and_main_paths_are_refused by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestCriticalPaths::test_arms_mixing_pull_request_and_main_paths_are_refused[pooled] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestCriticalPaths::test_outside_a_macos_stratum_paths_are_not_compared by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestCriticalPaths::test_outside_a_macos_stratum_paths_are_not_compared[per%20speed%20class] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestCriticalPaths::test_outside_a_macos_stratum_paths_are_not_compared by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestCriticalPaths::test_outside_a_macos_stratum_paths_are_not_compared[pooled] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_failed_task_in_a_candidate_repetition_rejects by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_failed_task_in_a_candidate_repetition_rejects[per%20speed%20class] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_failed_task_in_a_candidate_repetition_rejects by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_failed_task_in_a_candidate_repetition_rejects[pooled] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_gate_job_is_no_figure_under_test by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_gate_job_is_no_figure_under_test[per%20speed%20class] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_gate_job_is_no_figure_under_test by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_gate_job_is_no_figure_under_test[pooled] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_repetition_off_the_cpu_count_is_left_out_of_its_figure by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_repetition_off_the_cpu_count_is_left_out_of_its_figure[per%20speed%20class] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_repetition_off_the_cpu_count_is_left_out_of_its_figure by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_repetition_off_the_cpu_count_is_left_out_of_its_figure[pooled] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_repetition_without_the_lane_counts_zero by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_repetition_without_the_lane_counts_zero[per%20speed%20class] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_repetition_without_the_lane_counts_zero by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_repetition_without_the_lane_counts_zero[pooled] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_repetitions_tasks_are_figures_of_its_slug_on_its_os[macos] by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_repetitions_tasks_are_figures_of_its_slug_on_its_os[per%20speed%20class-macos] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_repetitions_tasks_are_figures_of_its_slug_on_its_os[macos] by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_repetitions_tasks_are_figures_of_its_slug_on_its_os[pooled-macos] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_repetitions_tasks_are_figures_of_its_slug_on_its_os[ubuntu] by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_repetitions_tasks_are_figures_of_its_slug_on_its_os[per%20speed%20class-ubuntu] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_repetitions_tasks_are_figures_of_its_slug_on_its_os[ubuntu] by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_repetitions_tasks_are_figures_of_its_slug_on_its_os[pooled-ubuntu] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_run_holding_the_other_arms_repetitions_is_refused_naming_it[baseline-candidate] by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_run_holding_the_other_arms_repetitions_is_refused_naming_it[per%20speed%20class-baseline-candidate] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_run_holding_the_other_arms_repetitions_is_refused_naming_it[baseline-candidate] by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_run_holding_the_other_arms_repetitions_is_refused_naming_it[pooled-baseline-candidate] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_run_holding_the_other_arms_repetitions_is_refused_naming_it[candidate-baseline] by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_run_holding_the_other_arms_repetitions_is_refused_naming_it[per%20speed%20class-candidate-baseline] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_run_holding_the_other_arms_repetitions_is_refused_naming_it[candidate-baseline] by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_run_holding_the_other_arms_repetitions_is_refused_naming_it[pooled-candidate-baseline] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_slower_candidate_regresses_its_experiment_figure by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_slower_candidate_regresses_its_experiment_figure[per%20speed%20class] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_slower_candidate_regresses_its_experiment_figure by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_slower_candidate_regresses_its_experiment_figure[pooled] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_top_up_adds_its_repetitions_to_its_arm[macos] by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_top_up_adds_its_repetitions_to_its_arm[per%20speed%20class-macos] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_top_up_adds_its_repetitions_to_its_arm[macos] by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_top_up_adds_its_repetitions_to_its_arm[pooled-macos] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_top_up_adds_its_repetitions_to_its_arm[ubuntu] by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_top_up_adds_its_repetitions_to_its_arm[per%20speed%20class-ubuntu] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_top_up_adds_its_repetitions_to_its_arm[ubuntu] by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_a_top_up_adds_its_repetitions_to_its_arm[pooled-ubuntu] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_an_arm_of_four_landed_repetitions_is_too_few by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_an_arm_of_four_landed_repetitions_is_too_few[per%20speed%20class] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_an_arm_of_four_landed_repetitions_is_too_few by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_an_arm_of_four_landed_repetitions_is_too_few[pooled] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_every_repetition_is_one_value_of_its_slug_on_its_os[macos] by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_every_repetition_is_one_value_of_its_slug_on_its_os[per%20speed%20class-macos] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_every_repetition_is_one_value_of_its_slug_on_its_os[macos] by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_every_repetition_is_one_value_of_its_slug_on_its_os[pooled-macos] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_every_repetition_is_one_value_of_its_slug_on_its_os[ubuntu] by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_every_repetition_is_one_value_of_its_slug_on_its_os[per%20speed%20class-ubuntu] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_every_repetition_is_one_value_of_its_slug_on_its_os[ubuntu] by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_every_repetition_is_one_value_of_its_slug_on_its_os[pooled-ubuntu] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_gate_jobs_give_no_figure_and_are_never_left_out by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_gate_jobs_give_no_figure_and_are_never_left_out[per%20speed%20class] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_gate_jobs_give_no_figure_and_are_never_left_out by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_gate_jobs_give_no_figure_and_are_never_left_out[pooled] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_two_oses_are_never_one_figure by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_two_oses_are_never_one_figure[per%20speed%20class] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_two_oses_are_never_one_figure by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_two_oses_are_never_one_figure[pooled] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_two_slugs_are_never_one_figure by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_two_slugs_are_never_one_figure[per%20speed%20class] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_two_slugs_are_never_one_figure by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestExperimentRuns::test_two_slugs_are_never_one_figure[pooled] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFailingCandidateRuns::test_a_failed_task_in_a_run_left_out_as_not_qualifying_rejects by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFailingCandidateRuns::test_a_failed_task_in_a_run_left_out_as_not_qualifying_rejects[per%20speed%20class] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFailingCandidateRuns::test_a_failed_task_in_a_run_left_out_as_not_qualifying_rejects by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFailingCandidateRuns::test_a_failed_task_in_a_run_left_out_as_not_qualifying_rejects[pooled] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFailingCandidateRuns::test_a_failed_task_in_the_baseline_does_not_reject by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFailingCandidateRuns::test_a_failed_task_in_the_baseline_does_not_reject[per%20speed%20class] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFailingCandidateRuns::test_a_failed_task_in_the_baseline_does_not_reject by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFailingCandidateRuns::test_a_failed_task_in_the_baseline_does_not_reject[pooled] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFailingCandidateRuns::test_a_task_failing_in_a_job_outside_the_stratum_still_rejects by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFailingCandidateRuns::test_a_task_failing_in_a_job_outside_the_stratum_still_rejects[per%20speed%20class] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFailingCandidateRuns::test_a_task_failing_in_a_job_outside_the_stratum_still_rejects by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFailingCandidateRuns::test_a_task_failing_in_a_job_outside_the_stratum_still_rejects[pooled] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFailingCandidateRuns::test_an_arm_improved_but_for_one_failed_task_is_rejected by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFailingCandidateRuns::test_an_arm_improved_but_for_one_failed_task_is_rejected[per%20speed%20class] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFailingCandidateRuns::test_an_arm_improved_but_for_one_failed_task_is_rejected by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFailingCandidateRuns::test_an_arm_improved_but_for_one_failed_task_is_rejected[pooled] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFailingCandidateRuns::test_the_same_arm_without_the_failure_is_accepted by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFailingCandidateRuns::test_the_same_arm_without_the_failure_is_accepted[per%20speed%20class] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFailingCandidateRuns::test_the_same_arm_without_the_failure_is_accepted by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFailingCandidateRuns::test_the_same_arm_without_the_failure_is_accepted[pooled] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFigureUnderTest::test_a_bare_task_run_in_several_steps_is_ambiguous by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFigureUnderTest::test_a_bare_task_run_in_several_steps_is_ambiguous[per%20speed%20class] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFigureUnderTest::test_a_bare_task_run_in_several_steps_is_ambiguous by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFigureUnderTest::test_a_bare_task_run_in_several_steps_is_ambiguous[pooled] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFigureUnderTest::test_an_unknown_figure_lists_the_figures_in_the_stratum by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFigureUnderTest::test_an_unknown_figure_lists_the_figures_in_the_stratum[per%20speed%20class] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFigureUnderTest::test_an_unknown_figure_lists_the_figures_in_the_stratum by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestFigureUnderTest::test_an_unknown_figure_lists_the_figures_in_the_stratum[pooled] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_fallen_lowest_count_is_rejected by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_fallen_lowest_count_is_rejected[per%20speed%20class] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_fallen_lowest_count_is_rejected by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_fallen_lowest_count_is_rejected[pooled] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_lane_absent_from_one_candidate_run_falls_to_zero by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_lane_absent_from_one_candidate_run_falls_to_zero[per%20speed%20class] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_lane_absent_from_one_candidate_run_falls_to_zero by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_lane_absent_from_one_candidate_run_falls_to_zero[pooled] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_lane_absent_from_the_candidate_is_rejected by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_lane_absent_from_the_candidate_is_rejected[per%20speed%20class] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_lane_absent_from_the_candidate_is_rejected by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_lane_absent_from_the_candidate_is_rejected[pooled] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_lane_in_one_leg_of_a_matrix_is_not_absent_from_the_other by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_lane_in_one_leg_of_a_matrix_is_not_absent_from_the_other[per%20speed%20class] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_lane_in_one_leg_of_a_matrix_is_not_absent_from_the_other by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_lane_in_one_leg_of_a_matrix_is_not_absent_from_the_other[pooled] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_lane_moved_to_another_job_of_the_os_has_not_fallen by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_lane_moved_to_another_job_of_the_os_has_not_fallen[per%20speed%20class] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_lane_moved_to_another_job_of_the_os_has_not_fallen by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_lane_moved_to_another_job_of_the_os_has_not_fallen[pooled] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_lane_of_a_run_admitting_no_job_is_listed_as_left_out by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_lane_of_a_run_admitting_no_job_is_listed_as_left_out[per%20speed%20class] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_lane_of_a_run_admitting_no_job_is_listed_as_left_out by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_lane_of_a_run_admitting_no_job_is_listed_as_left_out[pooled] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_lowest_count_equal_to_the_baselines_is_no_fall by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_lowest_count_equal_to_the_baselines_is_no_fall[per%20speed%20class] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_lowest_count_equal_to_the_baselines_is_no_fall by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestLaneCounts::test_a_lowest_count_equal_to_the_baselines_is_no_fall[pooled] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestNotJudged::test_a_figure_with_fewer_than_5_baseline_values_is_not_judged by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestNotJudged::test_a_figure_with_fewer_than_5_baseline_values_is_not_judged[per%20speed%20class] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestNotJudged::test_a_figure_with_fewer_than_5_baseline_values_is_not_judged by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestNotJudged::test_a_figure_with_fewer_than_5_baseline_values_is_not_judged[pooled] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestNotJudged::test_a_figure_with_fewer_than_5_values_is_not_judged by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestNotJudged::test_a_figure_with_fewer_than_5_values_is_not_judged[per%20speed%20class] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestNotJudged::test_a_figure_with_fewer_than_5_values_is_not_judged by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestNotJudged::test_a_figure_with_fewer_than_5_values_is_not_judged[pooled] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestQualifyingOnly::test_every_non_qualifying_run_is_left_out by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestQualifyingOnly::test_every_non_qualifying_run_is_left_out[per%20speed%20class] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestQualifyingOnly::test_every_non_qualifying_run_is_left_out by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestQualifyingOnly::test_every_non_qualifying_run_is_left_out[pooled] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestQualifyingOnly::test_without_it_a_non_qualifying_run_is_compared by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestQualifyingOnly::test_without_it_a_non_qualifying_run_is_compared[per%20speed%20class] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestQualifyingOnly::test_without_it_a_non_qualifying_run_is_compared by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestQualifyingOnly::test_without_it_a_non_qualifying_run_is_compared[pooled] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestRepeatedRuns::test_a_run_given_twice_is_refused_naming_it[across%20the%20arms] by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestRepeatedRuns::test_a_run_given_twice_is_refused_naming_it[per%20speed%20class-across%20the%20arms] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestRepeatedRuns::test_a_run_given_twice_is_refused_naming_it[across%20the%20arms] by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestRepeatedRuns::test_a_run_given_twice_is_refused_naming_it[pooled-across%20the%20arms] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestRepeatedRuns::test_a_run_given_twice_is_refused_naming_it[within%20an%20arm] by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestRepeatedRuns::test_a_run_given_twice_is_refused_naming_it[per%20speed%20class-within%20an%20arm] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestRepeatedRuns::test_a_run_given_twice_is_refused_naming_it[within%20an%20arm] by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestRepeatedRuns::test_a_run_given_twice_is_refused_naming_it[pooled-within%20an%20arm] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestRepeatedRuns::test_two_attempts_of_one_run_are_two_runs by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestRepeatedRuns::test_two_attempts_of_one_run_are_two_runs[per%20speed%20class] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestRepeatedRuns::test_two_attempts_of_one_run_are_two_runs by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestRepeatedRuns::test_two_attempts_of_one_run_are_two_runs[pooled] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestSpreads::test_a_jobs_spread_is_its_median_minimum_and_maximum by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestSpreads::test_a_jobs_spread_is_its_median_minimum_and_maximum[per%20speed%20class] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestSpreads::test_a_jobs_spread_is_its_median_minimum_and_maximum by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestSpreads::test_a_jobs_spread_is_its_median_minimum_and_maximum[pooled] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestSpreads::test_a_task_run_in_more_than_one_step_is_named_with_its_step by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestSpreads::test_a_task_run_in_more_than_one_step_is_named_with_its_step[per%20speed%20class] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestSpreads::test_a_task_run_in_more_than_one_step_is_named_with_its_step by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestSpreads::test_a_task_run_in_more_than_one_step_is_named_with_its_step[pooled] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestSpreads::test_a_tasks_timing_and_crates_are_figures_of_their_job by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestSpreads::test_a_tasks_timing_and_crates_are_figures_of_their_job[per%20speed%20class] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestSpreads::test_a_tasks_timing_and_crates_are_figures_of_their_job by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestSpreads::test_a_tasks_timing_and_crates_are_figures_of_their_job[pooled] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestSpreads::test_the_arms_name_their_resolved_runs by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestSpreads::test_the_arms_name_their_resolved_runs[per%20speed%20class] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestSpreads::test_the_arms_name_their_resolved_runs by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestSpreads::test_the_arms_name_their_resolved_runs[pooled] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_critical_path_that_is_not_reported_is_left_out by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_critical_path_that_is_not_reported_is_left_out[per%20speed%20class] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_critical_path_that_is_not_reported_is_left_out by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_critical_path_that_is_not_reported_is_left_out[pooled] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_critical_path_through_a_job_off_the_cpu_count_is_left_out by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_critical_path_through_a_job_off_the_cpu_count_is_left_out[per%20speed%20class] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_critical_path_through_a_job_off_the_cpu_count_is_left_out by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_critical_path_through_a_job_off_the_cpu_count_is_left_out[pooled] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_critical_path_with_its_ubuntu_job_on_4_cpus_is_admitted by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_critical_path_with_its_ubuntu_job_on_4_cpus_is_admitted[per%20speed%20class] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_critical_path_with_its_ubuntu_job_on_4_cpus_is_admitted by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_critical_path_with_its_ubuntu_job_on_4_cpus_is_admitted[pooled] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_failed_job_completed_and_is_admitted by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_failed_job_completed_and_is_admitted[per%20speed%20class] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_failed_job_completed_and_is_admitted by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_failed_job_completed_and_is_admitted[pooled] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_job_on_another_os_is_not_in_the_stratum by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_job_on_another_os_is_not_in_the_stratum[per%20speed%20class] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_job_on_another_os_is_not_in_the_stratum by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_job_on_another_os_is_not_in_the_stratum[pooled] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_job_outside_the_stratum_is_left_out_with_its_run[job_fields0-the%20job%20ran%20off%20the%20stratum's%20CPU%20count] by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_job_outside_the_stratum_is_left_out_with_its_run[per%20speed%20class-job_fields0-the%20job%20ran%20off%20the%20stratum's%20CPU%20count] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_job_outside_the_stratum_is_left_out_with_its_run[job_fields0-the%20job%20ran%20off%20the%20stratum's%20CPU%20count] by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_job_outside_the_stratum_is_left_out_with_its_run[pooled-job_fields0-the%20job%20ran%20off%20the%20stratum's%20CPU%20count] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_job_outside_the_stratum_is_left_out_with_its_run[job_fields1-the%20job%20did%20not%20complete] by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_job_outside_the_stratum_is_left_out_with_its_run[per%20speed%20class-job_fields1-the%20job%20did%20not%20complete] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_job_outside_the_stratum_is_left_out_with_its_run[job_fields1-the%20job%20did%20not%20complete] by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_job_outside_the_stratum_is_left_out_with_its_run[pooled-job_fields1-the%20job%20did%20not%20complete] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_job_outside_the_stratum_is_left_out_with_its_run[job_fields2-the%20job%20ran%20with%20no%20reported%20CPU%20count] by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_job_outside_the_stratum_is_left_out_with_its_run[per%20speed%20class-job_fields2-the%20job%20ran%20with%20no%20reported%20CPU%20count] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_job_outside_the_stratum_is_left_out_with_its_run[job_fields2-the%20job%20ran%20with%20no%20reported%20CPU%20count] by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_job_outside_the_stratum_is_left_out_with_its_run[pooled-job_fields2-the%20job%20ran%20with%20no%20reported%20CPU%20count] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_skipped_job_is_left_out_as_not_completed by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_skipped_job_is_left_out_as_not_completed[per%20speed%20class] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_skipped_job_is_left_out_as_not_completed by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_a_skipped_job_is_left_out_as_not_completed[pooled] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_an_ubuntu_job_is_admitted_on_any_cpu_count by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_an_ubuntu_job_is_admitted_on_any_cpu_count[per%20speed%20class] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_an_ubuntu_job_is_admitted_on_any_cpu_count by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestStratumSelection::test_an_ubuntu_job_is_admitted_on_any_cpu_count[pooled] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheComparisonDocument::test_it_carries_schema_version_1 by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheComparisonDocument::test_it_carries_schema_version_2 everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheComparisonDocument::test_it_round_trips by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheComparisonDocument::test_it_round_trips[per%20speed%20class] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheComparisonDocument::test_it_round_trips by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheComparisonDocument::test_it_round_trips[pooled] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_candidate_median_equal_to_the_baseline_minimum_is_within_noise by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_candidate_median_equal_to_the_baseline_minimum_is_within_noise[per%20speed%20class] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_candidate_median_equal_to_the_baseline_minimum_is_within_noise by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_candidate_median_equal_to_the_baseline_minimum_is_within_noise[pooled] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_crate_count_rising_from_zero_is_rejected by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_crate_count_rising_from_zero_is_rejected[per%20speed%20class] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_crate_count_rising_from_zero_is_rejected by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_crate_count_rising_from_zero_is_rejected[pooled] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_critical_path_above_the_baseline_maximum_is_rejected by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_critical_path_above_the_baseline_maximum_is_rejected[per%20speed%20class] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_critical_path_above_the_baseline_maximum_is_rejected by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_critical_path_above_the_baseline_maximum_is_rejected[pooled] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_critical_path_below_the_baseline_minimum_is_accepted by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_critical_path_below_the_baseline_minimum_is_accepted[per%20speed%20class] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_critical_path_below_the_baseline_minimum_is_accepted by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_critical_path_below_the_baseline_minimum_is_accepted[pooled] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_critical_path_equal_to_the_baseline_maximum_is_no_regression by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_critical_path_equal_to_the_baseline_maximum_is_no_regression[per%20speed%20class] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_critical_path_equal_to_the_baseline_maximum_is_no_regression by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_critical_path_equal_to_the_baseline_maximum_is_no_regression[pooled] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_job_median_above_the_baseline_maximum_is_rejected by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_job_median_above_the_baseline_maximum_is_rejected[per%20speed%20class] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_job_median_above_the_baseline_maximum_is_rejected by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_job_median_above_the_baseline_maximum_is_rejected[pooled] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_job_median_below_the_baseline_minimum_is_accepted by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_job_median_below_the_baseline_minimum_is_accepted[per%20speed%20class] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_job_median_below_the_baseline_minimum_is_accepted by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_job_median_below_the_baseline_minimum_is_accepted[pooled] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_job_median_equal_to_the_baseline_maximum_is_no_regression by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_job_median_equal_to_the_baseline_maximum_is_no_regression[per%20speed%20class] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_job_median_equal_to_the_baseline_maximum_is_no_regression by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_job_median_equal_to_the_baseline_maximum_is_no_regression[pooled] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_task_below_the_baseline_minimum_is_accepted by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_task_below_the_baseline_minimum_is_accepted[per%20speed%20class] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_task_below_the_baseline_minimum_is_accepted by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_task_below_the_baseline_minimum_is_accepted[pooled] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_task_rising_by_exactly_5_percent_is_no_regression by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_task_rising_by_exactly_5_percent_is_no_regression[per%20speed%20class] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_task_rising_by_exactly_5_percent_is_no_regression by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_task_rising_by_exactly_5_percent_is_no_regression[pooled] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_task_rising_by_more_than_5_percent_is_rejected by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_task_rising_by_more_than_5_percent_is_rejected[per%20speed%20class] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_task_rising_by_more_than_5_percent_is_rejected by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_a_task_rising_by_more_than_5_percent_is_rejected[pooled] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_another_task_rising_rejects_a_task_under_test_that_improved by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_another_task_rising_rejects_a_task_under_test_that_improved[per%20speed%20class] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_another_task_rising_rejects_a_task_under_test_that_improved by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTheVerdict::test_another_task_rising_rejects_a_task_under_test_that_improved[pooled] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTooFewRuns::test_a_baseline_of_4_counted_runs_judges_nothing by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTooFewRuns::test_a_baseline_of_4_counted_runs_judges_nothing[per%20speed%20class] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTooFewRuns::test_a_baseline_of_4_counted_runs_judges_nothing by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTooFewRuns::test_a_baseline_of_4_counted_runs_judges_nothing[pooled] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTooFewRuns::test_a_non_qualifying_run_is_not_counted_when_only_qualifying_runs_are by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTooFewRuns::test_a_non_qualifying_run_is_not_counted_when_only_qualifying_runs_are[per%20speed%20class] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTooFewRuns::test_a_non_qualifying_run_is_not_counted_when_only_qualifying_runs_are by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTooFewRuns::test_a_non_qualifying_run_is_not_counted_when_only_qualifying_runs_are[pooled] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTooFewRuns::test_a_run_whose_job_under_test_is_left_out_is_not_counted by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTooFewRuns::test_a_run_whose_job_under_test_is_left_out_is_not_counted[per%20speed%20class] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTooFewRuns::test_a_run_whose_job_under_test_is_left_out_is_not_counted by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTooFewRuns::test_a_run_whose_job_under_test_is_left_out_is_not_counted[pooled] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTooFewRuns::test_an_arm_of_4_counted_runs_judges_nothing_not_even_a_regression by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTooFewRuns::test_an_arm_of_4_counted_runs_judges_nothing_not_even_a_regression[per%20speed%20class] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTooFewRuns::test_an_arm_of_4_counted_runs_judges_nothing_not_even_a_regression by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestTooFewRuns::test_an_arm_of_4_counted_runs_judges_nothing_not_even_a_regression[pooled] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestValuesNotReported::test_a_job_whose_time_is_not_reported_is_listed_as_left_out by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestValuesNotReported::test_a_job_whose_time_is_not_reported_is_listed_as_left_out[per%20speed%20class] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestValuesNotReported::test_a_job_whose_time_is_not_reported_is_listed_as_left_out by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestValuesNotReported::test_a_job_whose_time_is_not_reported_is_listed_as_left_out[pooled] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestValuesNotReported::test_a_lane_count_not_reported_is_listed_as_left_out by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestValuesNotReported::test_a_lane_count_not_reported_is_listed_as_left_out[per%20speed%20class] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestValuesNotReported::test_a_lane_count_not_reported_is_listed_as_left_out by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestValuesNotReported::test_a_lane_count_not_reported_is_listed_as_left_out[pooled] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestValuesNotReported::test_a_task_without_its_finished_in_line_is_listed_as_left_out by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestValuesNotReported::test_a_task_without_its_finished_in_line_is_listed_as_left_out[per%20speed%20class] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestValuesNotReported::test_a_task_without_its_finished_in_line_is_listed_as_left_out by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison.py::TestValuesNotReported::test_a_task_without_its_finished_in_line_is_listed_as_left_out[pooled] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison_report.py::test_a_spread_is_printed_exactly_as_the_document_holds_it by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison_report.py::test_a_judged_classs_regressions_and_figures_not_judged_are_listed everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison_report.py::test_each_figures_spread_is_printed_per_arm_in_its_unit by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison_report.py::test_each_classs_spreads_are_printed_per_arm_in_their_unit everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison_report.py::test_failing_tasks_regressions_and_figures_not_judged_are_listed by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison_report.py::test_failing_tasks_are_listed everywhere
  - test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison_report.py::test_failing_tasks_regressions_and_figures_not_judged_are_listed by test:unit:tasks|macos|tests/unit/tasks/shared/ci_timing/test_comparison_report.py::test_a_judged_classs_regressions_and_figures_not_judged_are_listed everywhere
- **Lanes removed from a pipeline**: none
- **Baseline checks removed**: none
- **Baseline checks moved**: none

#### test:unit:tasks at 546182dbed8f: Top up the speed class an experiment is thinnest in

Recorded on 2026-12-29 (UTC), after the merge, on the user's decision in PP-1095 to account for the baseline references this CI change removed or renamed with a gate change entry, rather than narrow the CI-change definition.

- **Gate**: `test:unit:tasks`'s tests of the CI experiment harness, on `ubuntu-latest` and `macos-latest`, on pull requests and `main`
- **Replaced by**: the renamed tests listed below
- **Baseline references removed**: none
- **Baseline references replaced**:
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_push.py::test_a_second_commands_pre_check_counts_the_first_ones_runs by test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_push.py::test_a_second_commands_dry_run_counts_the_first_ones_runs everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_push.py::test_landed_repetitions_follow_each_attempts_run by test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_push.py::test_an_aa_experiments_landed_repetitions_follow_each_attempts_run everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_push.py::test_re_running_after_a_rejection_alternates_from_the_arm_behind by test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_push.py::test_re_running_after_a_rejection_alternates_by_the_larger_push everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_push.py::test_a_second_commands_pre_check_counts_the_first_ones_runs by test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_push.py::test_a_second_commands_dry_run_counts_the_first_ones_runs everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_push.py::test_landed_repetitions_follow_each_attempts_run by test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_push.py::test_an_aa_experiments_landed_repetitions_follow_each_attempts_run everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_push.py::test_re_running_after_a_rejection_alternates_from_the_arm_behind by test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_push.py::test_re_running_after_a_rejection_alternates_by_the_larger_push everywhere
- **Lanes removed from a pipeline**: none
- **Baseline checks removed**: none
- **Baseline checks moved**: none

#### test:unit:tasks at 08dbe9101818: Read finalise's push outcome per ref instead of failing blind

Recorded on 2026-12-29 (UTC), after the merge, on the user's decision in PP-1095 to account for the baseline references this CI change removed or renamed with a gate change entry, rather than narrow the CI-change definition.

- **Gate**: `test:unit:tasks`'s tests of the release tasks' git checkout, on `ubuntu-latest` and `macos-latest`, on pull requests and `main`
- **Replaced by**: the renamed tests listed below
- **Baseline references removed**: none
- **Baseline references replaced**:
  - test:unit:tasks|ubuntu|tests/unit/tasks/test_git.py::TestPush::test_pushes_over_a_token_authenticated_url_when_present by test:unit:tasks|ubuntu|tests/unit/tasks/test_git.py::TestReleaseCheckout::test_pushes_over_a_token_url_the_shell_expands everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/test_git.py::TestPush::test_pushes_to_origin_without_a_releaser_token by test:unit:tasks|ubuntu|tests/unit/tasks/test_git.py::TestReleaseCheckout::test_pushes_head_and_the_tag_to_origin_without_a_token everywhere
  - test:unit:tasks|macos|tests/unit/tasks/test_git.py::TestPush::test_pushes_over_a_token_authenticated_url_when_present by test:unit:tasks|macos|tests/unit/tasks/test_git.py::TestReleaseCheckout::test_pushes_over_a_token_url_the_shell_expands everywhere
  - test:unit:tasks|macos|tests/unit/tasks/test_git.py::TestPush::test_pushes_to_origin_without_a_releaser_token by test:unit:tasks|macos|tests/unit/tasks/test_git.py::TestReleaseCheckout::test_pushes_head_and_the_tag_to_origin_without_a_token everywhere
- **Lanes removed from a pipeline**: none
- **Baseline checks removed**: none
- **Baseline checks moved**: none

#### test:unit:tasks at 4730306f4f71: [PP-1072] Remove the CI experiment harness's daily macOS job-hours limit

Recorded on 2026-12-29 (UTC), after the merge, on the user's decision in PP-1095 to account for the baseline references this CI change removed or renamed with a gate change entry, rather than narrow the CI-change definition.

- **Gate**: `test:unit:tasks`'s tests of the CI experiment harness, on `ubuntu-latest` and `macos-latest`, on pull requests and `main`
- **Replaced by**: the renamed tests listed below
- **Baseline references removed**:
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_annotations.py::test_a_reason_is_titled_by_its_stable_name_and_says_what_it_means[at%20most%204%20macOS%20job-hours%20a%20day] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_budget.py::test_a_job_counts_to_the_utc_day_it_started everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_budget.py::test_a_job_started_at_midnight_counts_to_the_new_day everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_budget.py::test_a_sibling_counts_finished_durations_and_the_rest_at_their_timeouts[75-True] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_budget.py::test_a_sibling_counts_finished_durations_and_the_rest_at_their_timeouts[76-False] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_budget.py::test_an_unfinished_sibling_macos_job_counts_at_its_timeout everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_budget.py::test_at_most_four_macos_job_hours_a_day[210-True] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_budget.py::test_at_most_four_macos_job_hours_a_day[211-False] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_budget.py::test_macos_job_hours_do_not_hold_back_an_ubuntu_run everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_budget.py::test_queued_siblings_with_unexpanded_matrices_count_at_their_timeouts[105-True] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_budget.py::test_queued_siblings_with_unexpanded_matrices_count_at_their_timeouts[106-False] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_budget.py::test_the_daily_limits_clear_at_utc_midnight[macos%20job-hours] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_push.py::test_every_budget_limit_refuses_the_push_with_exit_75[at%20most%204%20macOS%20job-hours%20a%20day] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_run_plan.py::test_planned_macos_job_hours_sum_the_macos_jobs_timeouts everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_schedule.py::test_a_pair_filling_the_days_macos_hours_exactly_still_fits[60-paired%20attempts] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_schedule.py::test_a_pair_filling_the_days_macos_hours_exactly_still_fits[61-alternating%20single-repetition%20attempts] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_annotations.py::test_a_reason_is_titled_by_its_stable_name_and_says_what_it_means[at%20most%204%20macOS%20job-hours%20a%20day] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_budget.py::test_a_job_counts_to_the_utc_day_it_started everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_budget.py::test_a_job_started_at_midnight_counts_to_the_new_day everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_budget.py::test_a_sibling_counts_finished_durations_and_the_rest_at_their_timeouts[75-True] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_budget.py::test_a_sibling_counts_finished_durations_and_the_rest_at_their_timeouts[76-False] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_budget.py::test_an_unfinished_sibling_macos_job_counts_at_its_timeout everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_budget.py::test_at_most_four_macos_job_hours_a_day[210-True] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_budget.py::test_at_most_four_macos_job_hours_a_day[211-False] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_budget.py::test_macos_job_hours_do_not_hold_back_an_ubuntu_run everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_budget.py::test_queued_siblings_with_unexpanded_matrices_count_at_their_timeouts[105-True] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_budget.py::test_queued_siblings_with_unexpanded_matrices_count_at_their_timeouts[106-False] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_budget.py::test_the_daily_limits_clear_at_utc_midnight[macos%20job-hours] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_push.py::test_every_budget_limit_refuses_the_push_with_exit_75[at%20most%204%20macOS%20job-hours%20a%20day] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_run_plan.py::test_planned_macos_job_hours_sum_the_macos_jobs_timeouts everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_schedule.py::test_a_pair_filling_the_days_macos_hours_exactly_still_fits[60-paired%20attempts] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_schedule.py::test_a_pair_filling_the_days_macos_hours_exactly_still_fits[61-alternating%20single-repetition%20attempts] everywhere
- **Baseline references replaced**:
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_budget.py::test_the_daily_limits_clear_at_utc_midnight[runs] by test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_budget.py::test_the_daily_run_limit_clears_at_utc_midnight everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_push.py::test_off_peak_a_macos_pair_beyond_the_days_hours_alternates by test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_push.py::test_off_peak_a_long_macos_pair_is_never_one_multi_repetition_attempt everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_push.py::test_off_peak_a_macos_pair_that_fits_the_day_is_pushed_together by test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_push.py::test_off_peak_a_macos_pair_runs_side_by_side_one_repetition_at_a_time everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_schedule.py::test_a_macos_pair_beyond_the_days_hours_alternates_off_peak by test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_schedule.py::test_off_peak_a_long_macos_pair_still_runs_one_repetition_at_a_time everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_schedule.py::test_a_macos_pair_that_fits_the_day_is_paired_off_peak by test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_schedule.py::test_off_peak_a_macos_pair_runs_side_by_side_one_repetition_at_a_time everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_schedule.py::test_the_macos_hours_already_used_today_count_against_the_pair by test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_schedule.py::test_the_macos_hours_already_used_today_do_not_split_the_pair everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_budget.py::test_the_daily_limits_clear_at_utc_midnight[runs] by test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_budget.py::test_the_daily_run_limit_clears_at_utc_midnight everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_push.py::test_off_peak_a_macos_pair_beyond_the_days_hours_alternates by test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_push.py::test_off_peak_a_long_macos_pair_is_never_one_multi_repetition_attempt everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_push.py::test_off_peak_a_macos_pair_that_fits_the_day_is_pushed_together by test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_push.py::test_off_peak_a_macos_pair_runs_side_by_side_one_repetition_at_a_time everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_schedule.py::test_a_macos_pair_beyond_the_days_hours_alternates_off_peak by test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_schedule.py::test_off_peak_a_long_macos_pair_still_runs_one_repetition_at_a_time everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_schedule.py::test_a_macos_pair_that_fits_the_day_is_paired_off_peak by test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_schedule.py::test_off_peak_a_macos_pair_runs_side_by_side_one_repetition_at_a_time everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_schedule.py::test_the_macos_hours_already_used_today_count_against_the_pair by test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_schedule.py::test_the_macos_hours_already_used_today_do_not_split_the_pair everywhere
- **Lanes removed from a pipeline**: none
- **Baseline checks removed**: none
- **Baseline checks moved**: none

#### test:unit:tasks at cd9d0a6bf41b: Push macOS experiments as single-repetition attempts at any time of day

Recorded on 2026-12-29 (UTC), after the merge, on the user's decision in PP-1095 to account for the baseline references this CI change removed or renamed with a gate change entry, rather than narrow the CI-change definition.

- **Gate**: `test:unit:tasks`'s tests of the CI experiment harness, on `ubuntu-latest` and `macos-latest`, on pull requests and `main`
- **Replaced by**: the renamed tests listed below
- **Baseline references removed**: none
- **Baseline references replaced**:
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_commands.py::test_a_refused_push_exits_by_the_class_of_its_refusal[AlternationPausedError] by test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_commands.py::test_a_refused_push_exits_by_the_class_of_its_refusal[SingleRepetitionsPausedError] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_push.py::test_a_window_opening_off_peak_pairs_what_remains by test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_push.py::test_a_window_opening_off_peak_runs_the_arms_side_by_side everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_schedule.py::test_an_experiment_on_macos_and_ubuntu_follows_the_macos_rule[state1-paired%20attempts] by test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_schedule.py::test_an_experiment_on_macos_and_ubuntu_follows_the_macos_rule[state1-paired%20single-repetition%20attempts] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_commands.py::test_a_refused_push_exits_by_the_class_of_its_refusal[AlternationPausedError] by test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_commands.py::test_a_refused_push_exits_by_the_class_of_its_refusal[SingleRepetitionsPausedError] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_push.py::test_a_window_opening_off_peak_pairs_what_remains by test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_push.py::test_a_window_opening_off_peak_runs_the_arms_side_by_side everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_schedule.py::test_an_experiment_on_macos_and_ubuntu_follows_the_macos_rule[state1-paired%20attempts] by test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_schedule.py::test_an_experiment_on_macos_and_ubuntu_follows_the_macos_rule[state1-paired%20single-repetition%20attempts] everywhere
- **Lanes removed from a pipeline**: none
- **Baseline checks removed**: none
- **Baseline checks moved**: none

#### test:unit:tasks at a9691d30f6a8: Fetch jobs only for runs in flight and stop reading job timings

Recorded on 2026-12-29 (UTC), after the merge, on the user's decision in PP-1095 to account for the baseline references this CI change removed or renamed with a gate change entry, rather than narrow the CI-change definition.

- **Gate**: `test:unit:tasks`'s tests of the CI experiment harness, on `ubuntu-latest` and `macos-latest`, on pull requests and `main`
- **Replaced by**: the renamed tests listed below
- **Baseline references removed**: none
- **Baseline references replaced**:
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_actions_state.py::test_a_finished_experiment_run_keeps_its_jobs_and_needs_no_plan by test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_actions_state.py::test_a_finished_experiment_run_needs_no_plan everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_actions_state.py::test_a_finished_experiment_run_keeps_its_jobs_and_needs_no_plan by test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_actions_state.py::test_a_finished_experiment_run_needs_no_plan everywhere
- **Lanes removed from a pipeline**: none
- **Baseline checks removed**: none
- **Baseline checks moved**: none

#### test:unit:tasks at 7306b004f0d1: Raise the CI experiment harness's daily experiment-run limit to 60

Recorded on 2026-12-29 (UTC), after the merge, on the user's decision in PP-1095 to account for the baseline references this CI change removed or renamed with a gate change entry, rather than narrow the CI-change definition.

- **Gate**: `test:unit:tasks`'s tests of the CI experiment harness, on `ubuntu-latest` and `macos-latest`, on pull requests and `main`
- **Replaced by**: the renamed tests listed below
- **Baseline references removed**: none
- **Baseline references replaced**:
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_annotations.py::test_a_reason_is_titled_by_its_stable_name_and_says_what_it_means[at%20most%2024%20experiment%20runs%20a%20day] by test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_annotations.py::test_a_reason_is_titled_by_its_stable_name_and_says_what_it_means[at%20most%2060%20experiment%20runs%20a%20day] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_budget.py::test_at_most_24_experiment_runs_a_day_counting_the_planned_run[23-True] by test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_budget.py::test_at_most_60_experiment_runs_a_day_counting_the_planned_run[59-True] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_budget.py::test_at_most_24_experiment_runs_a_day_counting_the_planned_run[24-False] by test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_budget.py::test_at_most_60_experiment_runs_a_day_counting_the_planned_run[60-False] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_gate.py::test_the_gate_counts_itself_once_among_the_days_runs[23-True] by test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_gate.py::test_the_gate_counts_itself_once_among_the_days_runs[59-True] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_gate.py::test_the_gate_counts_itself_once_among_the_days_runs[24-False] by test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_gate.py::test_the_gate_counts_itself_once_among_the_days_runs[60-False] everywhere
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_push.py::test_every_budget_limit_refuses_the_push_with_exit_75[at%20most%2024%20experiment%20runs%20a%20day] by test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_push.py::test_every_budget_limit_refuses_the_push_with_exit_75[at%20most%2060%20experiment%20runs%20a%20day] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_annotations.py::test_a_reason_is_titled_by_its_stable_name_and_says_what_it_means[at%20most%2024%20experiment%20runs%20a%20day] by test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_annotations.py::test_a_reason_is_titled_by_its_stable_name_and_says_what_it_means[at%20most%2060%20experiment%20runs%20a%20day] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_budget.py::test_at_most_24_experiment_runs_a_day_counting_the_planned_run[23-True] by test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_budget.py::test_at_most_60_experiment_runs_a_day_counting_the_planned_run[59-True] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_budget.py::test_at_most_24_experiment_runs_a_day_counting_the_planned_run[24-False] by test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_budget.py::test_at_most_60_experiment_runs_a_day_counting_the_planned_run[60-False] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_gate.py::test_the_gate_counts_itself_once_among_the_days_runs[23-True] by test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_gate.py::test_the_gate_counts_itself_once_among_the_days_runs[59-True] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_gate.py::test_the_gate_counts_itself_once_among_the_days_runs[24-False] by test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_gate.py::test_the_gate_counts_itself_once_among_the_days_runs[60-False] everywhere
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_push.py::test_every_budget_limit_refuses_the_push_with_exit_75[at%20most%2024%20experiment%20runs%20a%20day] by test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_push.py::test_every_budget_limit_refuses_the_push_with_exit_75[at%20most%2060%20experiment%20runs%20a%20day] everywhere
- **Lanes removed from a pipeline**: none
- **Baseline checks removed**: none
- **Baseline checks moved**: none

#### test-integration and test-e2e: run their macOS jobs only on pushes to main (PP-1133)

- **Gate**: the `macos-latest` jobs of `test-integration` and `test-e2e` on pull requests, until the last stage of PP-1129 puts them back
- **Replaced by**: the same jobs on pushes to `main`, which the prerelease still needs
- **Baseline references removed**: none
- **Baseline references replaced**: none
- **Lanes removed from a pipeline**:
  - test:e2e:visualiser|macos on every run in pull request
  - test:integration:conformance|macos on every run in pull request
  - test:integration:deny|macos on every run in pull request
  - test:integration:design-automation|macos on every run in pull request
  - test:integration:dev|macos on every run in pull request
  - test:integration:entrypoint|macos on every run in pull request
  - test:integration:eval-fixtures|macos on every run in pull request
  - test:integration:evals|macos on every run in pull request
  - test:integration:fixture-size|macos on every run in pull request
  - test:integration:hooks|macos on every run in pull request
  - test:integration:release-guard|macos on every run in pull request
  - test:integration:research|macos on every run in pull request
  - test:integration:skill-invocation|macos on every run in pull request
  - test:integration:tasks|macos on every run in pull request
  - test:integration:visualiser|macos on every run in pull request
- **Baseline checks removed**:
  - macos|step|actions/cache@55cc8345863c7cc4c66a329aec7e433d2d1c52a9 in pull request
  - macos|task|build:cli:dev in pull request
  - macos|task|build:cli:fixture-size in pull request
  - macos|task|build:server:dev in pull request
  - macos|task|deps:install:cargo-sources in pull request
  - macos|task|deps:install:playwright in pull request
- **Baseline checks moved**: none

## Ordinary removals and renames

#### e94535710672: Guard the gate's tools step against removal and reordering

- **Commit**: e945357106727d03a1cc10c554ac0eab21c2b6a4
- **Baseline references removed**: none
- **Baseline references renamed**:
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_guard.py::test_each_breakage_reports_exactly_its_rules[another%20action%20at%20the%20tool%20install's%20position]
  - test:unit:tasks|ubuntu|tests/unit/tasks/ci_experiment/test_guard.py::test_each_breakage_reports_exactly_its_rules[the%20gate%20tool%20install's%20env%20changed]
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_guard.py::test_each_breakage_reports_exactly_its_rules[another%20action%20at%20the%20tool%20install's%20position]
  - test:unit:tasks|macos|tests/unit/tasks/ci_experiment/test_guard.py::test_each_breakage_reports_exactly_its_rules[the%20gate%20tool%20install's%20env%20changed]

#### f62118f57738: Tidy the job token tests' names and shared constants

- **Commit**: f62118f5773894d78328178314fa356778dd86b3
- **Baseline references removed**: none
- **Baseline references renamed**:
  - test:unit:tasks|ubuntu|tests/unit/tasks/test_cpu_count_report_workflow.py::test_the_cpu_count_form_rejects_known_bad_shapes[_set_up_the_runner_between_mise_and_the_report-check-cli]
  - test:unit:tasks|macos|tests/unit/tasks/test_cpu_count_report_workflow.py::test_the_cpu_count_form_rejects_known_bad_shapes[_set_up_the_runner_between_mise_and_the_report-check-cli]

#### fbbaf691b962: Keep the read-back judgement clear of the Linear escaper

- **Commit**: fbbaf691b96290190f1454e9528f9dc7f06c308e
- **Baseline references removed**: none
- **Baseline references renamed**:
  - test:integration:pup|ubuntu|tests/integration/pup/test_import_rule.py::test_work_adapters_body_rule_rejects_importing_adf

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

#### speed-calibration-ubuntu-2: holds

- **Stratum and runner label**: ubuntu, on `ubuntu-latest`
- **Probe checksum**: `cd057ad050d3ab64`, the pinned checksum, on every
  one of the 20 probe lines; the shipped workload is the all-core,
  single-core and memory parts
- **Experiment slug**: `speed-calibration-ubuntu-2`, an A/A experiment of
  `test-integration` on `ubuntu-latest`, 10 repetitions per arm, pushed at
  09:23:50 on 2026-12-24 (UTC); every repetition succeeded
- **Base commit**: `9435838d` (the merge of PR #334), as both base and
  candidate
- **Run IDs per arm**:
  - baseline: 51554964779 (attempt 1, reps 1–10)
  - candidate: 51554964640 (attempt 1, reps 1–10)
- **Repetitions**: all 20 considered, from `mise run measure:calibrate-speed
  -- --experiment speed-calibration-ubuntu-2 --os ubuntu`; figures in
  seconds, each probe figure with its lowest and highest repeat, and the
  probe step's time:

  | run ID | rep | arm | all-core (lowest, highest) | single-core (lowest, highest) | memory (lowest, highest) | probe step | release-guard | warm | group |
  | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
  | 51554964779 | 1 | baseline | 1.0548 (1.0368, 1.3484) | 0.0935 (0.0932, 0.0938) | 0.0835 (0.083, 0.0845) | 13 | 1118.58 | warm | slow |
  | 51554964640 | 1 | candidate | 1.4002 (1.3915, 1.4194) | 0.1042 (0.104, 0.1045) | 0.1363 (0.1352, 0.1367) | 16 | 1115.23 | warm | slow |
  | 51554964779 | 2 | baseline | 0.7275 (0.7157, 0.808) | 0.0703 (0.0699, 0.071) | 0.1714 (0.1586, 0.1776) | 10 | 840.51 | warm | fast |
  | 51554964640 | 2 | candidate | 0.9858 (0.9777, 1.1701) | 0.0785 (0.0782, 0.0792) | 0.1069 (0.1064, 0.1401) | 14 | 970.35 | warm | fast |
  | 51554964779 | 3 | baseline | 0.7821 (0.7758, 0.7921) | 0.0705 (0.0701, 0.0706) | 0.11 (0.1089, 0.1105) | 12 | 879.5 | warm | fast |
  | 51554964640 | 3 | candidate | 0.7884 (0.7865, 0.791) | 0.0697 (0.0696, 0.0699) | 0.1108 (0.1103, 0.1116) | 11 | 928.63 | warm | fast |
  | 51554964779 | 4 | baseline | 0.8008 (0.7984, 0.8055) | 0.0709 (0.0708, 0.0712) | 0.1109 (0.1099, 0.1118) | 14 | 875.06 | warm | fast |
  | 51554964640 | 4 | candidate | 1.0699 (1.0436, 1.3432) | 0.0926 (0.0926, 0.094) | 0.0849 (0.0829, 0.0878) | 13 | 1116.95 | warm | slow |
  | 51554964779 | 5 | baseline | 0.6321 (0.6233, 0.6448) | 0.0552 (0.0545, 0.0556) | 0.0703 (0.0698, 0.0722) | 10 | 855.12 | warm | fast |
  | 51554964640 | 5 | candidate | 0.7906 (0.7895, 1.0208) | 0.0691 (0.069, 0.0704) | 0.1073 (0.1068, 0.1088) | 11 | 864.85 | warm | fast |
  | 51554964779 | 6 | baseline | 0.7845 (0.7794, 0.7856) | 0.0696 (0.0695, 0.0697) | 0.1066 (0.1059, 0.1079) | 11 | 871 | warm | fast |
  | 51554964640 | 6 | candidate | 1.0435 (1.0372, 1.2728) | 0.0938 (0.0933, 0.0951) | 0.0826 (0.0819, 0.0851) | 14 | 1127.39 | warm | slow |
  | 51554964779 | 7 | baseline | 0.6077 (0.5938, 0.6132) | 0.0529 (0.0516, 0.0548) | 0.0718 (0.0708, 0.0725) | 11 | 772.58 | warm | fast |
  | 51554964640 | 7 | candidate | 0.7613 (0.7526, 0.9757) | 0.0704 (0.0703, 0.0708) | 0.1082 (0.1082, 0.1183) | 10 | 837.69 | warm | fast |
  | 51554964779 | 8 | baseline | 0.8234 (0.8222, 0.8593) | 0.0749 (0.0746, 0.0755) | 0.1067 (0.1057, 0.1094) | 14 | 870.41 | warm | fast |
  | 51554964640 | 8 | candidate | 0.7255 (0.7184, 0.7974) | 0.0763 (0.0761, 0.0806) | 0.1082 (0.1081, 0.1183) | 9 | 813.09 | warm | fast |
  | 51554964779 | 9 | baseline | 0.581 (0.5774, 0.5904) | 0.0519 (0.051, 0.0534) | 0.0682 (0.068, 0.0688) | 8 | 720.22 | warm | fast |
  | 51554964640 | 9 | candidate | 1.0403 (1.0298, 1.0424) | 0.0929 (0.0926, 0.0936) | 0.0864 (0.0857, 0.0868) | 13 | 1087.29 | warm | slow |
  | 51554964779 | 10 | baseline | 0.6901 (0.6836, 0.6914) | 0.0601 (0.0588, 0.0604) | 0.0771 (0.0756, 0.0771) | 12 | 905.22 | warm | fast |
  | 51554964640 | 10 | candidate | 0.7246 (0.7187, 0.7387) | 0.074 (0.0735, 0.0742) | 0.11 (0.1094, 0.1255) | 10 | 837.07 | warm | fast |

- **Cold count**: 0; all 20 repetitions were warm
- **Guard band per part**: all-core 0.3116 (baseline rep 1: lowest 1.0368,
  highest 1.3484); single-core 0.0045 (candidate rep 8: lowest 0.0761,
  highest 0.0806); memory 0.0337 (candidate rep 2: lowest 0.1064, highest
  0.1401)
- **Result**: holds. The release-guard figures split into fast (15
  repetitions, 720.22 to 970.35) and slow (5 repetitions, baseline rep 1
  and candidate reps 1, 4, 6 and 9, 1087.29 to 1127.39). All three parts
  were tried:
  - all-core: fast 0.581 to 0.9858, slow 1.0403 to 1.4002, in the release
    guard's order; gap 0.0545, 0.17 guard bands, short by 0.5687 of twice
    the guard band (0.6232)
  - single-core: fast 0.0519 to 0.0785, slow 0.0926 to 0.1042, in the
    release guard's order; gap 0.0141, 3.13 guard bands, beyond twice the
    guard band (0.009) by 0.0051
  - memory: fast 0.0682 to 0.1714, slow 0.0826 to 0.1363; the groups
    overlap by 0.0888
- **Classifying part and why**: single-core, the only part that separates
  the groups by more than twice its guard band. Classes: fast, observed
  0.0519 to 0.0785, class span 0.0474 to 0.083; slow, observed 0.0926 to
  0.1042, class span 0.0881 to 0.1087
- **Status**: committed with the calibration file's ubuntu entry

Notes:

- Stalls and guard bands, from `highest - figure` against `figure` for
  each repetition:
  - all-core: the guard band comes from baseline rep 1's one outlier
    repeat (excess 0.2936 on a figure of 1.0548), but it is not alone:
    five more repetitions, in both groups, carry excesses of 0.18 to 0.27
    on figures from 0.76 to 1.07 (candidate reps 2, 4, 5, 6 and 7). An
    excess of about the same length whatever the figure points to stalls
    of a fixed length, as in the first experiment; the median ignores
    them, the guard band does not. The all-core part is unchanged since
    the first experiment, and fails the same way (0.17 guard bands both
    times).
  - single-core: the guard band comes from candidate rep 8's one outlier
    repeat (excess 0.0043 on a figure of 0.0763); the next largest excess
    is 0.0019. Without it the band would be about 0.0032, and the
    separation wider.
  - memory: the guard band comes from candidate rep 2's one outlier repeat
    (excess 0.0332 on a figure of 0.1069; the next largest is 0.0155), but
    the part fails on overlap, not on its band: its figures do not follow
    the release guard's groups.
- Probe step: 8 to 16 s, within the 20 s ubuntu budget (D44). Fast
  runners took 8 to 14 s, slow ones 13 to 16 s (candidate rep 1, 16 s, is
  the longest); 14 of the 20 steps took more than 10 s.
- The slow group has 5 repetitions, against 8 in the first experiment;
  single-core's gap is 1.57 times twice its guard band.
- The macOS live check (Phase 5 step 4) is deferred: hosted macOS
  runners are scarce, and `e1-release-guard-macos-2` is already landing
  probe-bearing macOS repetitions, so a separate probe check would compete
  with it for the same runners. Its probe lines are read for the check once
  it has landed enough.

## Classifying measure searches

#### ubuntu against speed-calibration-ubuntu-2: no candidate qualifies

- **Work item**: PP-1075, Classify runner speed on what job time
  actually depends on
- **Calibration in force**: `runner_speed_calibration.toml` with sha256
  `f2f1c4dbc6fc9a0201ec8f2712ea55085f2a7618e56e4d7e44e92e2c6d046ad2`;
  stratum ubuntu, classifying part single-core, guard band 0.0045 s
- **Source experiments and runs**:
  - calibration: `speed-calibration-ubuntu-2`, runs 51554964779
    (baseline) and 51554964640 (candidate), its inputs read from that
    experiment's table under "Runner speed calibrations", which holds
    every figure, lowest and highest calibration reads; 20 warm
    repetitions in groups of 15 (fast) and 5 (slow)
  - judged: `e1-release-guard-ubuntu-2`, 27 baseline and 23 candidate
    landed repetitions, on the figure `job:e1-release-guard-ubuntu-2 /
    ubuntu-latest` (the release-guard task figure gives the same class
    verdicts); baseline runs 51798493221, 51849294360, 51869748986,
    51872390660, 51951449280, 51952797404, 51958793032 and 51963239081;
    candidate runs 51798492921, 51849294380, 51869748630, 51958792800 and
    51963238524
  - held out: `e1-release-guard-ubuntu-without-lane`, not judged, as no
    new calibration exists
- **Selection criteria**:
  - S1: `measure:calibrate-speed` holds; every adjacent gap on every
    placing figure exceeds twice that figure's guard band; and each guard
    band is at least the largest figure-less-lowest difference of any
    warm repetition on that figure
  - S2: at least 80% of each arm's landed `e1-release-guard-ubuntu-2`
    runs lie in judged classes, and no judged class names a pre-lane task
    (`build:server:dev`, `build:cli:dev`, `build:cli:fixture-size`) as a
    regression, while the calibration in force names at least one
  - S3: `speed-calibration-ubuntu-2`'s baseline and candidate arms are
    judged in at least one class, and the verdict is not rejected
  - S4: with each candidate run's `build:server:dev` figure raised by
    10%, every judged class rejects, naming `build:server:dev`
  - a criterion that could not be judged is recorded with its reason: S3
    is "not evaluated" for every candidate, as no copy of the A/A runs is
    saved and re-fetching them would decide nothing, since each candidate
    already fails S1 or S2; S2 and S4 are "not judged" for a candidate
    whose calibration does not hold; a candidate that holds but fails S1
    only on the guard band floor is still judged on S2 and S4
- **Candidates**: K0 to K7 keep PP-1063's grouping (release-guard time,
  a gap above 10% starting a group); G1 to G3 regroup. A figure-less-lowest
  floor of 0.0263 s (all-core) and 0.0013 s (single-core) applies; the
  multiple is the narrowest adjacent gap over twice the guard band. S4
  and the smallest rise say nothing about a class that already names
  `build:server:dev` before any rise, as every candidate's fast class
  (G1's class 2) does. For K0 to K4 the slow class alone sets the 9–10%.
  For K5, K6 and G1, whose only judged class is that one, S4's yes and
  the 1% are vacuous: they show the false rejection already there, not
  that a 1% regression would be caught:

  | candidate | bands (s) | S1 holds; band ≥ floor; narrowest gap ÷ 2·band | S2 judged runs (b, c); pre-lane named | S3 | S4 | smallest rise named everywhere | tie-break: judged E1 runs; narrowest multiple | fails |
  | --- | --- | --- | --- | --- | --- | --- | --- | --- |
  | K0 single-core, widest spread (control, in force) | 0.0045 | yes; yes; 1.567 | 26/27 (96%), 23/23 (100%); yes: `build:cli:fixture-size`, `build:server:dev` (fast) | not evaluated | yes | 10% | 49; 1.567 | S2 |
  | K1 all-core, largest figure-less-lowest | 0.0263 | yes; yes; 1.036 | 26/27, 23/23; yes (same two, fast) | not evaluated | yes | 9% | 49; 1.036 | S2 |
  | K2 all-core, median spread | 0.0247 | yes; **no** (0.0247 < 0.0263); 1.103 | 26/27, 23/23; yes (fast) | not evaluated | yes | 9% | 49; 1.103 | S1, S2 |
  | K3 all-core, trimmed widest spread | 0.2996 | **no**; yes; 0.091 | not judged | not evaluated | not judged | not judged | not judged | S1 |
  | K4 all-core, median spread floored | 0.0263 | yes; yes; 1.036 | 26/27, 23/23; yes (fast) | not evaluated | yes | 9% | 49; 1.036 | S2 |
  | K5 all-core + single-core, largest figure-less-lowest | 0.0263; 0.0013 | yes; yes; 1.036 and 5.423 | 15/27 (56%), 15/23 (65%); slow class under the run threshold (9 b, 4 c); no job placed differently by the two placing figures; yes (fast) | not evaluated | yes, vacuously | 1%, vacuously | 30; 1.036 | S2 (coverage and pre-lane) |
  | K6 all-core + single-core, median floored | 0.0263; 0.0013 | yes; yes; 1.036 and 5.423 | as K5 | not evaluated | yes, vacuously | 1%, vacuously | 30; 1.036 | S2 (coverage and pre-lane) |
  | K7 all-core + single-core, widest spread | 0.3116; 0.0045 | **no** (all-core 0.087); yes; 0.087 and 1.567 | not judged | not evaluated | not judged | not judged | not judged | S1 |
  | G1 grouped on all-core; all-core, largest figure-less-lowest | 0.0263 | yes (5 groups: 3, 11, 1, 4, 1); yes; 1.036 | 9/27 (33%), 11/23 (48%); yes: `build:cli:dev`, `build:cli:fixture-size`, `build:server:dev` (class 2) | not evaluated | yes, vacuously | 1%, vacuously | 20; 1.036 | S2 (coverage and pre-lane) |
  | G2 release-guard 5%; all-core, largest figure-less-lowest | 0.0263 | **no** (groups 1, 1, 13, 5; 0.464); yes; 0.464 | not judged | not evaluated | not judged | not judged | not judged | S1 |
  | G3 release-guard 5%; single-core, widest spread | 0.0045 | **no** (0.111); yes; 0.111 | not judged | not evaluated | not judged | not judged | not judged | S1 |

- **Outcome**: no candidate qualifies. S2 rules out every candidate whose
  calibration holds, because a judged class still names pre-lane tasks;
  S1 rules out the rest. There is no gap outside the probe's noise where
  the E1 arms differ: the calibration's all-core figures from 0.6901 to
  0.8234 s have no adjacent gap above 0.0526 s, twice the smallest guard
  band the floor admits, and the arms' fast-class all-core medians,
  0.7328 and 0.7847 s, both lie among them. The grouping was explored
  only as far as G1 to G3
- **Reproduction**: the script and its expected output are the
  "Appendix: the evaluation script" and "Appendix: the expected output"
  of `meta/research/codebase/2026-12-26-draft-g3rqsw-classifying-runner-speed-on-what-job-time-depends-on.md`,
  run against the code of commit `94d7a120` on `main` (the merge of PR
  #344); the script uses internal APIs, so it is valid only at that
  revision. The search ran on a change that added only documents under
  `meta/` to that commit, so its code was the same. From the repository
  root, with the script extracted to `<script.py>`: `mise exec -- uv run python -I -c "import sys;
  sys.path.insert(0, '.'); sys.argv = ['x',
  'meta/measurements/PP-1014-experiment-ledger.md', '<copies root>'];
  exec(open('<script.py>').read())"`, then `diff` its output against the
  expected output, the K0 block first. It makes no request. Refill a
  copies root with `mise run measure:ci-run -- <run-id>` for each judged
  run; reproducible until about 2027-03-24, when GitHub stops keeping the
  logs. Reproduced exactly on 2026-12-26
- **Follow-up**: PP-1076, Make the runner-speed probe separate
  multi-core speed differences of a few percent

#### ubuntu grouping tasks against speed-calibration-ubuntu-2: no candidate qualifies

- **Work item**: PP-1100, Group runner speed calibration on a
  compile-heavy figure
- **Calibration in force**: `runner_speed_calibration.toml` with sha256
  `f2f1c4dbc6fc9a0201ec8f2712ea55085f2a7618e56e4d7e44e92e2c6d046ad2`;
  stratum ubuntu, classifying part single-core, guard band 0.0045 s,
  grouping task `test:integration:release-guard`
- **Source experiments and runs**: the calibration experiment is
  `speed-calibration-ubuntu-2`, baseline run 51554964779 and candidate
  run 51554964640. Release-guard still had its long compile there and
  separated the classes: 720.22–970.35 s fast and 1087.29–1127.39 s
  slow, a class gap of +12.1%. For this search no experiment was pushed.
  Its figures come from the `test-integration` jobs of 40 CI runs on
  `ubuntu-latest`, created from 12:28 on 2026-12-28 to 23:33 on
  2026-12-29 (UTC), after PP-1022 merged. Every checkout includes its
  merge commit, `d66ee540`. They are not every run of that window:
  cancelled runs, runs not yet finished and some failed runs of other
  branches are left out. More jobs could only narrow the gaps, so they
  could not make a failing candidate qualify. Each run was read at its
  latest attempt and is given as run ID/attempt, under the class the
  calibration in force places its job in:
  - fast, 19 jobs, all warm: 52378081926/4, 52506185380/5,
    52395678104/2, 52608485948/1, 52367808740/1, 52524441079/1,
    52617357164/1, 52369219451/1, 52629585723/1, 52557103142/1,
    52582370841/3, 52628450609/1, 52607869967/1, 52616955738/2,
    52533816980/1, 52405734124/2, 52594654357/1, 52594299397/1 and
    52377726904/3
  - slow, 18 jobs, all warm: 52500706311/1, 52604937610/2,
    52541146360/1, 52624905378/1, 52631415021/1, 52395031255/1,
    52505697574/1, 52413245303/1, 52575643413/2, 52578315468/1,
    52402240065/1, 52601969402/1, 52352662113/1, 52357375576/4,
    52539274800/1, 52637549539/1, 52525692518/1 and 52616139647/2
  - left out, 3 jobs: 52295065038/3 (fast, but cold), 52356925128/2
    (single-core 0.0862 s, between the classes) and 52584867065/1
    (single-core 0.1091 s, beyond the slow class)
- **Selection criteria**: the candidates are the job's five tasks that run
  a cargo build. A candidate qualifies when its `Finished in` figures for
  all 37 warm, placed jobs, sorted and split wherever the next figure is
  more than 10% above the one before, give exactly the fast and the slow
  jobs, every fast figure below every slow one. The user decided on
  2026-12-30 that every such job must separate, not 4 fast and 4 slow ones
  chosen from them. Every candidate could be judged
- **Candidates**: only the grouping task varies. The placing figure is
  single-core and the guard band 0.0045 s, the widest spread, for every
  candidate, as in the calibration in force. Figures are in seconds. The
  class gap is how far the lowest slow figure lies above the highest fast
  one, and a negative one means the classes overlap. Groups are listed
  fastest first, as fast + slow jobs:

  | candidate | fast | slow | class gap | groups | fails |
  | --- | --- | --- | --- | --- | --- |
  | `build:cli:fixture-size` | 26.7–38.14 | 39.47–49.51 | +3.5% | 1 + 0, 18 + 18 | one group holds both classes |
  | `test:integration:release-guard` (in force) | 27.44–37.64 | 37.08–46.08 | −1.5% | 19 + 18 | classes overlap; one group |
  | `build:cli:dev` | 46.3–76.68 | 70.12–98.63 | −8.6% | 19 + 18 | classes overlap; one group |
  | `test:integration:visualiser` | 73.3–105.0 | 85.92–128.16 | −18.2% | 19 + 15, 0 + 3 | classes overlap; a group holds both |
  | `build:server:dev` | 31.74–76.87 | 44.99–106.97 | −41.5% | 15 + 15, 4 + 0, 0 + 3 | classes overlap; a group holds both |

- **Outcome**: no candidate qualifies. The two causes found:
  - `build:cli:dev` and `build:server:dev` share cargo's debug build lock,
    and whichever starts first wins it: server in 30 of the 37 jobs, cli
    in 7. A slow runner whose `build:cli:dev` wins the lock beats a fast
    one whose build loses it, and the 7 jobs are the two groups of 4 and 3
    that split off for `build:server:dev`. Taking the later of the two
    builds removes the race, but its class gap is still only 3.3%. The race
    also accounts for most of `test:integration:visualiser`'s failure. The
    3 slow jobs that split off are the 3 whose `build:cli:dev` won the lock,
    and its highest fast figure, 105.0 s, is from another such job. Over
    the 30 jobs whose server build won, its class gap is −2.8%, not −18.2%.
    The classes still overlap there, so it fails without the race too
  - `build:cli:fixture-size` and release-guard are short compiles beside
    other work, so contention moves them by about as much as runner speed
    does. The lock is not their cause: over those 30 jobs their class gaps
    are the same as over all 37. PP-1022 removed the long compile in
    release-guard, and no long compile is left in the job

  No other task of the job qualifies either. `test:integration:deny`,
  which builds nothing, orders the classes with a gap of 4.2%. A smaller
  percentage in the rule does not help: for `build:cli:fixture-size` and
  `test:integration:deny`, the two figures that order the classes, the
  widest gap inside a class (10.6% and 6.8%) exceeds the class gap.

  The user decided on 2026-12-30 to close the search on this record: the
  committed classes stay and release-guard stays the grouping task. They
  still fit: every slow `build:cli:fixture-size` figure is above every
  fast one. The user also decided that no calibration experiment runs,
  because its result would almost certainly not hold, and a result that
  does not hold is not written. In 2,000 random draws of 20 of the 39 warm
  jobs for each candidate, run through the shipped `calibrate`,
  `build:cli:fixture-size` and release-guard held 17 times each,
  `build:cli:dev` once and the others never. The draws overlap, so they
  are a guide and not a probability. They also come from many commits,
  where an experiment uses one, which may narrow the spread a little. No
  script for the draws is kept. Until the follow-up lands, ubuntu has no
  working way to recalibrate. An ordinary comparison can already ask for
  it: one that holds a job beyond the class spans, as 52584867065/1 is,
  reports `recalibration_needed`. Until then, keep the committed classes
  and do not push a calibration experiment for that report. The task does
  not guard against one: on ubuntu, `--write` also writes a one group
  observed result, release-guard's in 1,532 of the 2,000 draws, and that
  would replace the two committed classes with one
- **Reproduction**: each job's figures are in the "Appendix: the figures"
  of `meta/research/codebase/2026-12-29-PP-1100-grouping-figures-for-the-runner-speed-calibration.md`.
  The script that recomputes the table above from them, and its expected
  output, are the "Appendix: recomputing the five figures" of
  `meta/plans/2026-12-30-PP-1100-pass-the-grouping-task-into-the-runner-speed-calibration.md`.
  It uses only the standard library and no code of this repository, so it
  runs at any revision that holds both documents. The research document
  read has sha256
  `0b2690a3d2f533fb5a585614b29665d88a74c2f82350241aceba126b23d2561c`.
  From the repository root, with the script extracted to `<script.py>`:
  `python3 <script.py> <research document>`. To read a run again, use `mise run measure:ci-run --
  <run-id>/<attempt>`; GitHub keeps the logs until about 2027-03-28
- **Follow-up**: PP-1076, Make the runner-speed probe separate
  multi-core speed differences of a few percent, which takes over the
  search for a grouping figure

## Runner speed probe checks

#### e1-release-guard-macos-2: macos-latest

- **OS label**: `macos-latest`
- **Runner CPU count**: 3 on every repetition read
- **Experiment slug**: `e1-release-guard-macos-2`, E1's experiment of the
  release guard on `macos-latest`, on base `6b5ce800`, which carries the
  three-part probe. The base comes from the experiment's design; each of
  the five runs' attempt commits, read with `gh api`, has `6b5ce800` as
  its parent. The check reads E1's landed repetitions rather than a
  probe check of its own; `measure:calibrate-speed` refuses an experiment
  that is not A/A, so each run was read with `mise run measure:ci-run`
  on 2026-12-25 (UTC), 20 GitHub API requests in all
- **Run IDs**: 51706940578, 51713722233 and 51762957631 (baseline reps
  2, 3 and 5), 51701341666 and 51718254100 (candidate reps 7 and 9), each
  attempt 1 and each a success
- **Repetitions**: figures in seconds, each probe figure with its lowest
  and highest repeat, the checksum its probe line carried and its probe
  step time as `measure:ci-run` records it:

  | run ID | rep | arm | CPUs | all-core (lowest, highest) | single-core (lowest, highest) | memory (lowest, highest) | checksum | probe step |
  | --- | --- | --- | --- | --- | --- | --- | --- | --- |
  | 51706940578 | 2 | baseline | 3 | 0.7718 (0.6794, 0.8918) | 0.1147 (0.1096, 0.1563) | 0.0783 (0.0717, 0.0860) | `cd057ad050d3ab64` | 11 |
  | 51713722233 | 3 | baseline | 3 | 1.0429 (1.0139, 1.1628) | 0.1618 (0.1506, 0.1749) | 0.1218 (0.1018, 0.2181) | `cd057ad050d3ab64` | 15 |
  | 51762957631 | 5 | baseline | 3 | 0.8849 (0.8487, 1.0582) | 0.1215 (0.1072, 0.1261) | 0.0771 (0.0745, 0.0793) | `cd057ad050d3ab64` | 13 |
  | 51701341666 | 7 | candidate | 3 | 1.1765 (0.9224, 1.3206) | 0.1577 (0.1464, 0.1962) | 0.0968 (0.0863, 0.1122) | `cd057ad050d3ab64` | 16 |
  | 51718254100 | 9 | candidate | 3 | 0.8275 (0.7825, 0.9257) | 0.1084 (0.0972, 0.1215) | 0.0646 (0.0634, 0.0747) | `cd057ad050d3ab64` | 11 |

  Every probe step ran straight after "Report the runner's CPU counts"
  and succeeded. Candidate rep 7's step took 16.08 s by its log, from
  01:35:54.06 to the next step's start at 01:36:10.13 (UTC)
- **Pass criterion**: met. Five repetitions, at least the 3 required,
  landed on 3-CPU `macos-latest` runners, each carrying the pinned
  checksum, and every probe step took at most the 20 s macOS budget,
  11 to 16 s. Candidate rep 7 (run 51701341666), at 16 s, was over the
  15 s budget the check was first read against; the user raised the
  macOS budget to 20 s, the same as ubuntu's, on 2026-12-25
- **Status**: passed
