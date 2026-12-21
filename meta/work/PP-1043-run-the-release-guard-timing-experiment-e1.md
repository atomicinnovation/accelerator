---
type: "work-item"
id: "PP-1043"
external_id: "PP-1043"
aliases: ["draft-ydjsy4"]
title: "Run the release-guard timing experiment (E1)"
date: "2026-12-16T23:01:50+00:00"
author: "Toby Clemson"
producer: "extract-work-items"
status: "draft"
kind: "spike"
priority: "medium"
parent: "work-item:PP-1014"
blocks: ["work-item:PP-1022"]
blocked_by: ["work-item:PP-1020", "work-item:PP-1015"]
relates_to: ["codebase-research:2026-12-16-PP-1014-ci-pipeline-speed", "work-item:PP-1039", "work-item:PP-1017"]
source: "work-item:PP-1014"
tags: ["build-system", "ci", "performance", "release-guard", "experiments"]
last_updated: "2026-12-21T01:47:19+00:00"
last_updated_by: "Toby Clemson"
schema_version: 1
---
# PP-1043: Run the release-guard timing experiment (E1)

**Kind**: Spike
**Status**: Draft
**Priority**: Medium
**Author**: Toby Clemson

## Summary

`test:integration:release-guard` sets the length of both integration jobs,
and so the critical path of every pull request, but pytest captures its
cargo output, so no log shows where its time goes. This spike runs the
research's experiment E1 through the CI experiment harness. It finds which
units rebuild, whether `target/release-guard` restores warm and how much
of the time is LTO, so that PP-1022 can choose its design from evidence.
It first carries out PP-1015's post-merge live verification (Phase 9),
including the A/A run that is the ledger's first iteration.

## Context

Child of PP-1014, group "Stage 1: tuning what exists". Research
ranked-list reference: E1, which gates [3] (PP-1022). See the epic for the
targets, decision rule, guardrails and budget this item works within.

What the research found:

- release-guard runs, in its own `CARGO_TARGET_DIR=cli/target/release-guard`,
  two `cargo build --release` passes (thin LTO, strip, debug assertions on)
  of the five loopback-seamed binaries, one without features and one with
  `test-loopback`, then a `cargo check --release --keep-going` with debug
  assertions off, then the byte scan and the release launcher's stamp
  checks (`tests/integration/release_guard/test_release_guard.py`).
- It takes about 1100 s on ubuntu (885–1242), 1448–1965 s on 3-CPU macOS
  and 589–676 s on 5-CPU macOS. The last other integration task ends at
  378–546 s, 915–985 s and 236–314 s respectively.
- It took 1124 s with a fresh cache, within the range seen with a stale
  one. The research concluded that the release LTO builds themselves, not
  a cold cache, make it slow, but could not see inside the lane to confirm
  it.
- `test-integration` lists `cli -> target/release-guard` as a rust-cache
  workspace, so that a warm run would only relink the seamed binaries
  (PP-747's design). rust-cache prunes workspace crates before saving, so
  how much of the release graph a restore brings back is unknown.
- [3]'s options are: (a) make the lane visible first; (b) a minimal canary
  crate under the same release profile and marker mechanism, plus
  per-package `cargo check --release`; (c) one release target dir shared
  with `fixture-size`, so one release graph is built, not two; (d) its own
  job, in parallel. Which one pays depends on what E1 finds.

Since the research, PP-1039 (the cargo cache fix, [1]) and PP-1045 (CPU
counts and named tests in every job) have merged. This spike is blocked by
PP-1015 (the experiment harness and ledger, PR #316) and PP-1020 (the CI
timing tool, PR #319).

## Requirements

### 1. PP-1015's live verification (Phase 9)

PP-1015's plan hands its live checks to this item's agent, to run after
PP-1015 merges and the confirming prerelease after PR #301 has completed,
and before E1. The steps are those of the plan's Phase 9:

1. the A/A run on `check-cli`, ubuntu, with one `main` commit as both arms
2. the runs' shape and the arms' overlap
3. job names and CPU-count reports
4. restore without save
5. a top-up of one arm
6. a changed step in the candidate
7. a direct push granting `actions: write`, refused by the gate
8. a direct push while a pull-request run has a macOS job queued or
   running, refused by the gate
9. the ledger's first iteration, with the run IDs and observations
10. opt-in saving, or its recorded deferral

Then, once `measure:compare-ci` is available, the A/A comparison and
decision are recorded in that iteration.

Which of these gate E1:

| Step | Gates E1? | Why |
|---|---|---|
| 1–7 and 9 | Yes | They show the harness measures and guards correctly. |
| A/A comparison and decision | Yes, for judging E1 | If the decision rule accepts the A/A candidate, the harness is biased: E1 may run, but no comparison of its arms is recorded as a finding until the bias is fixed. |
| 8 | No | It needs a real pull-request macOS job to coincide; this item's own pull request qualifies. It is added to the A/A iteration when it runs. |
| 10 | No | A saving push is refused while the repository's caches leave less than 20 GB of headroom, which waits on PP-1017. If no room has been freed by the time E1 ends, the deferral to the first of PP-1017, PP-1016 and PP-1028 to opt in to saving is recorded instead. |

Once step 8 is recorded and step 10 is done or its deferral recorded, this
item's agent moves PP-1015 to done.

### 2. E1's questions

For `test:integration:release-guard` in `test-integration`, on ubuntu and
on 3-CPU macOS, after a restore of `main`'s cache entries as a pull
request's first push sees it:

1. **Which units rebuild.** In each of the three cargo invocations, which
   units compile and which are fresh: third-party crates, workspace crates,
   build scripts and the five binaries. How many rebuild only because the
   second build adds `test-loopback`, and whether the release check reuses
   anything the builds produced.
2. **Whether `target/release-guard` restores warm.** Whether the rust-cache
   restore is a full match for `test-integration`'s key, whether it brings
   back the release dependency graph under `target/release-guard`, and so
   whether a warm run only relinks, as PP-747 intended.
3. **The LTO share.** What share of each build's time goes to the seamed
   binaries' final codegen, thin LTO and link, against compiling the units
   beneath them, and so how much a smaller or LTO-free canary could save.
4. **The lane's whole time.** How the three invocations, the byte scan and
   the stamp checks add up to the task's `Finished in` time, and how much
   sharing the runner with the other integration tasks slows the lane.

### 3. How E1 runs through the harness

- **Job under test**: `test-integration`, on `ubuntu-latest` and
  `macos-latest`, one slug per OS, pushed only through
  `ci-experiment:push`, restore-only, within the epic's budget, which the
  push and the in-run gate enforce.
- **Baseline arm**: the base `main` commit, unchanged, so that it measures
  release-guard exactly as pull requests run it today.
- **Candidate arm**: a commit on top of the base that only adds
  diagnostics and changes nothing the lane builds, tests or asserts:
  - cargo's per-unit output from each of release-guard's cargo invocations
    reaches the job log as the task's output, so `measure:ci-run` counts
    the crates the task compiled and the log shows which units were fresh
  - each invocation runs with `--timings`, and its report can be read
    after the run, either kept as a run artefact or with the needed
    figures written to the log
  - the candidate's tree leaves `tasks/ci_experiment/`, `pyproject.toml`
    and `uv.lock` as the base has them, which the push requires
- **Repetitions**: the harness default of 5 landed repetitions per arm and
  OS. macOS runs alternate single-repetition attempts under the macOS
  budget, so they may span more than one day.
- **Perturbation check**: `measure:compare-ci --figure
  task:test:integration:release-guard`, per OS stratum (`--os ubuntu`, and
  `--os macos --cpus 3`), compares the two arms. If the candidate's
  diagnostics regress the task by the decision rule, the findings say so
  and give the candidate's figures as an upper bound.
- **Strata**: macOS findings are judged on 3-CPU runners. Any 5-CPU
  repetitions are recorded separately, as bonus data, as the epic requires.
- **Records**: every run is read with `measure:ci-run`, and each
  repetition's rust-cache key and hit state are taken from its record.

### 4. Ledger entries

In `meta/measurements/PP-1014-experiment-ledger.md`, using its iteration
template:

- **The A/A iteration** (Phase 9 step 9), the ledger's first: the A/A run
  IDs per arm and steps 2–7's observations with their run IDs, then the
  comparison and decision from `measure:compare-ci`, and later step 8's
  observation and step 10's outcome or deferral.
- **One E1 iteration per OS slug**: the hypothesis (the two LTO release
  builds themselves, not a cold cache, set the lane's time), the predicted
  figures from the research, the falsifier (most of the time going to
  third-party or workspace units that a warm restore should have kept),
  the base commit, the run IDs per arm, the perturbation comparison, and a
  decision recorded as diagnostic, not for merge, with no pull request and
  no post-merge comparison. Each is complete once its findings are
  recorded.

### 5. Output for PP-1022

The findings are written into this item, linked from the ledger entries,
and are enough for PP-1022 to choose among options (a)–(d) without
running another experiment. For each OS they give:

- the answer to each question above, with its figures and run IDs
- the time each option would remove from the lane, estimated from the
  timings, with the evidence behind each estimate
- any finding that changes PP-1022's premise, such as a restore that is
  not warm, which would make cache work (PP-1017) part of the design

### Out of scope

- Changing release-guard, its cache or `main.yml` on `main`; that is
  PP-1022's work, as a gate change for the user's decision.
- E1's other experiments (the cache key bump and the prerelease
  `cargo zigbuild` timings).
- A saving experiment, or seeding a cache for E1.

### Time-box

Three working days of agent effort after both blockers merge and the
confirming prerelease has completed, not counting time spent waiting on
the budget, on runner queues or for step 8's macOS coincidence. If the
diagnostics cannot reach the log without changing what the lane builds,
the spike stops and reports the options.

## Acceptance Criteria

- [ ] Given PP-1015 has merged and the confirming prerelease after PR #301
      has completed, when Phase 9 steps 1–7 and 9 run, then each is
      observed as the plan describes and recorded, with run IDs, in the
      ledger's first iteration before E1's first push.
- [ ] Given `measure:compare-ci` is available, when the A/A arms are
      compared on `check-cli`, ubuntu, then the comparison and decision
      are recorded in that iteration; and if the decision rule accepts the
      A/A candidate, no E1 comparison is recorded as a finding until the
      harness's bias is fixed.
- [ ] Phase 9 step 8 is recorded in the A/A iteration when a pull-request
      macOS job first coincides with a direct push, and step 10 is
      recorded as done or as deferred to the first of PP-1017, PP-1016 and
      PP-1028 to opt in to saving; PP-1015 is then moved to done.
- [ ] Given a baseline arm at an unchanged `main` commit and a candidate
      arm that differs from it only by diagnostics, when E1 runs
      `test-integration` through `ci-experiment:push` on ubuntu and macOS,
      then each arm lands at least 5 repetitions per OS stratum (macOS on
      3-CPU runners) and every push is restore-only.
- [ ] Given the candidate's runs, when they are read with
      `measure:ci-run`, then for every candidate repetition the record for
      `test:integration:release-guard` reports the third-party crates the
      task compiled, the log shows the units rebuilt and fresh in each of
      its three cargo invocations, and the `--timings` figures can be read.
- [ ] The perturbation comparison for each OS stratum is recorded, and any
      candidate regression is stated with its effect on the findings.
- [ ] For each OS, the findings answer questions 1–4 with figures and run
      IDs, including the rust-cache hit state and key of every repetition.
- [ ] One E1 iteration per OS is recorded in the ledger with every
      template field filled and the decision "diagnostic, not for merge".
- [ ] The findings give, for each of PP-1022's options (a)–(d), the
      estimated time it would remove from the lane on each OS and the
      evidence for it, and PP-1022 links to them.

## Open Questions

- None.

## Dependencies

- Blocked by: PP-1020 (the CI timing tool, PR #319) and PP-1015 (the
  experiment harness and ledger, PR #316). Phase 9 also waits on the
  confirming prerelease after PR #301.
- Blocks: PP-1022.
- Related: PP-1039 (the cargo cache fix, merged), whose keys decide what a
  restore brings back; PP-1017 (cache tidy-up), which Phase 9 step 10
  waits on, and which a cold restore would make part of PP-1022's design.

## Assumptions

- A pull request's first push restores `main`'s entries, as an experiment
  does, so E1's restore is the case most pull requests see. Until PP-1017
  stops pull requests saving, a later push of the same pull request may
  restore its own entry instead; E1 does not measure that case.
- Making cargo's output visible and adding `--timings` does not change
  which units cargo builds. The perturbation check tests their effect on
  time.
- `measure:ci-run` and `measure:compare-ci` read experiment runs, with
  several repetitions of the job in one run, as they read pull-request
  runs. The A/A comparison is the first to rely on it.

## Technical Notes

- The candidate's diagnostics belong in the release-guard test's cargo
  invocations, for example by streaming cargo's stderr to the task's
  output rather than capturing it, and in `main.yml` only if a step is
  needed to keep the `--timings` reports. The harness's guard decides
  whether an artefact upload is admitted; if not, the figures are written
  to the log.
- Stable cargo's `--timings` writes an HTML report under
  `target/release-guard/cargo-timings/`; each invocation overwrites
  `cargo-timing.html` but also keeps a timestamped copy.
- `test-integration` holds `actions: write` on `main` so that the cargo
  cache guard can delete a stale entry; the guard refuses that permission
  in an experiment workflow, so the generated workflow's handling of it is
  what E1 runs under.
- Expected cost per OS slug: 10 `test-integration` repetitions. On 3-CPU
  macOS at about 30 minutes each that is about 5 macOS job-hours, so the
  macOS runs span at least two UTC days under the 4-hour daily limit.

## Drafting Notes

- The baseline arm is `main` unchanged and the candidate adds only
  diagnostics, so the baseline measures exactly what pull requests pay
  and the perturbation check shows whether the diagnostics cost anything.
  Adding diagnostics to both arms would leave no unperturbed reference.
- One slug per OS, so ubuntu's paired runs are not held back by the macOS
  alternation.
- Read "the A/A decision gates E1" as gating E1's recorded comparisons,
  not its runs, since E1's per-unit figures do not depend on the decision
  rule.
- The findings live on this item, linked from the ledger entries and from
  PP-1022, since the ledger's template has no field for per-unit findings.
- Set the time-box at three working days of agent effort; the epic gave
  none.
- Added PP-1039 and PP-1017 as related, for the reasons under
  Dependencies.
- PR #316 adds a handover line to this item recording the A/A duty; this
  version carries that duty under Requirements, so the line is superseded
  when the two meet.

## References

- Source: `meta/work/PP-1014-get-fast-trustworthy-ci-feedback-across-the-whole-pipeline.md`
- Codebase research: `meta/research/codebase/2026-12-16-PP-1014-ci-pipeline-speed.md`
  (E1 under "Measurement and experiment approach", [3] in the ranked
  list, and release-guard in the integration job and the cache analysis)
- Harness plan: `meta/plans/2026-12-20-PP-1015-ci-experiment-harness-and-ledger.md`
  (Phase 9)
- Ledger: `meta/measurements/PP-1014-experiment-ledger.md`
- Related: PP-1015, PP-1020, PP-1022, PP-1039, PP-1017, PP-747
- `tests/integration/release_guard/test_release_guard.py`,
  `.github/workflows/main.yml` (`test-integration`)
