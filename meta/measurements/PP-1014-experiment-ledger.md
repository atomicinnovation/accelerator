# PP-1014 experiment ledger

Every iteration of every PP-1014 improvement loop is recorded here: its
hypothesis, predicted saving and falsifier, the experiment's run IDs per
arm, the decision with its measured saving and, for a merged change, the
post-merge comparison. The ledger also records each gate change, each stage
or loop closed below target and each child abandoned by the user's
decision. The comparisons and measured savings come from PP-1020's CI
timing tool; this ledger only records them.

Append entries to the section for their kind, copying the kind's template
below and filling in every field.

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
```

### Gate change

```markdown
#### <gate>: <one-line summary>

- **Gate**: <the gate changed or removed>
- **Replaced by**: <what replaces it>
- **Baseline tests its replacements cover**: <the baseline tests the
  replacements still run>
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

## Iterations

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

## Gate changes

## Closures below target

## Abandoned children
